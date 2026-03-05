# Foundation Protocol 特性分析与多协议对比

> 本文档以"特性为主线"展开 FP 的独有能力，并与 Agent Protocol、MCP、A2A、ACP 做结构性对比。  
> 每项特性给出：设计结构 → 与其他协议的差异 → 最匹配场景。

---

## 一、联邦发现（Federation）

FP 的联邦发现由 3 个组件组成，核心思路是 **"每个 Agent 服务发布一张签名身份卡，通过目录服务互相发现"**。

### 1.1 Server Card — 联邦身份证

```python
@dataclass
class FPServerCard:
    card_id: str            # 卡片唯一 ID
    entity_id: str          # 实体 ID（全局唯一）
    fp_version: str         # 协议版本
    rpc_url: str            # JSON-RPC 端点（如 https://agent-a.com/rpc）
    well_known_url: str     # 自描述端点（如 https://agent-a.com/.well-known/fp-server.json）

    # 签名三件套（要么全有，要么全无）
    sign_alg: str | None    # "ed25519"
    key_ref: str | None     # 公钥引用
    signature: str | None   # 签名值

    # 时间控制
    issued_at: str          # 签发时间
    expires_at: str         # 过期时间
    ttl_seconds: int        # 默认 600 秒（10 分钟）
```

**签名流程**（`card_signing.py`）：

```text
1. canonical_card_payload(card)
   → 移除 signature 字段
   → JSON 序列化（sort_keys=True, 确定性格式）
   → UTF-8 编码 → bytes

2. sign_server_card(private_key_pem, key_ref, ttl=600)
   → 填充 issued_at / expires_at / ttl_seconds
   → 用 Ed25519 私钥签名 canonical payload
   → 写入 sign_alg="ed25519", key_ref, signature

3. verify_server_card(card, public_keys_dict)
   → 查找 key_ref 对应的公钥
   → 验证 signature 与 canonical payload 是否匹配
   → 返回 True/False

4. ensure_not_expired(card)
   → 检查 expires_at 是否已过
   → 过期则抛出 FPError(entity_id=...)
```

**关键设计**：签名保证卡片不可伪造，TTL 保证过期卡自动失效，确定性 JSON 序列化保证跨实现一致性。

### 1.2 Directory Service — 联邦电话簿

```python
class DirectoryEntry:
    card: FPServerCard       # 服务器卡片
    healthy: bool = True     # 健康状态
    health_reason: str|None  # 不健康原因
    last_heartbeat_at: str   # 最后心跳时间

class DirectoryService:
    _entries: dict[str, DirectoryEntry]  # 内存存储 + RLock 线程安全
    _publish_acl: set[str]               # 谁有权发布
    _read_acl: set[str]                  # 谁有权查询
```

**5 个核心操作**：

```text
┌─────────────────────────────────────────────────────────────┐
│  publish(card, caller_entity_id)                            │
│    1. _authorize_publish(caller) → ACL 检查                 │
│    2. _verify_signature(card) → 签名验证                    │
│    3. ensure_not_expired(card) → 过期检查                   │
│    4. _entries[entity_id] = DirectoryEntry(card)            │
├─────────────────────────────────────────────────────────────┤
│  resolve(entity_id, caller_entity_id)                       │
│    1. _authorize_read(caller) → ACL 检查                    │
│    2. _get_valid_entry(entity_id) → 查找 + 过期校验         │
│    3. 可选: require_healthy=True → 只返回健康的             │
├─────────────────────────────────────────────────────────────┤
│  list(caller_entity_id, healthy_only=True)                  │
│    → 返回所有 ACL 允许的、未过期的、健康的卡片              │
├─────────────────────────────────────────────────────────────┤
│  heartbeat(entity_id)                                       │
│    → 刷新 TTL + 更新 last_heartbeat_at                     │
│    → 可选传入新 card（签名卡轮换）                          │
├─────────────────────────────────────────────────────────────┤
│  set_health(entity_id, healthy, reason)                     │
│  health(entity_id) → 返回健康状态 + 最后心跳时间            │
└─────────────────────────────────────────────────────────────┘
```

### 1.3 Network Resolver — 联邦路由器

```text
           ┌───────────────────┐
           │  NetworkResolver  │
           └──────┬────────────┘
                  │
    ┌─────────────┼─────────────┐
    ▼             ▼             ▼
InMemory     fetch_server_card()   RemoteFPClient
Directory    (从 well_known_url     (HTTP JSON-RPC
              获取远端卡片)           + 重试 + 熔断)
```

**完整发现 → 调用流程**：

```text
1. Agent A 想调用 Agent B（只知道 entity_id="agent-b"）

2. NetworkResolver.resolve("agent-b")
   → 查 InMemoryDirectory
   → 找到 FPServerCard(rpc_url="https://b.example.com/rpc")

3. NetworkResolver 创建 RemoteFPClient(
       base_url="https://b.example.com/rpc",
       retry_policy=RetryPolicy(max_attempts=3, backoff=2.0),
       circuit_breaker=CircuitBreaker(threshold=5, timeout=5)
   )

4. RemoteFPClient 发送 JSON-RPC 请求
   → 失败时指数退避重试（带抖动防惊群）
   → 连续 5 次失败则熔断器打开，直接拒绝后续请求
   → 5 秒后半开状态，允许一次试探

5. 或者：fetch_server_card("https://b.example.com/.well-known/fp-server.json")
   → HTTP GET 获取卡片 JSON
   → 反序列化为 FPServerCard
   → ensure_not_expired() 校验
   → 可用于首次发现（不需要预注册到 Directory）
```

### 1.4 联邦发现对比

| 能力 | FP | Agent Protocol | MCP | A2A | ACP |
|------|-----|----------------|-----|-----|-----|
| 身份卡模型 | FPServerCard（签名 + TTL + 能力） | 无 | 无 | Agent Card（能力声明，无签名） | 无标准定义 |
| 签名验证 | Ed25519 签名，任何人可独立验签 | 无 | 无 | 无内建签名 | 无 |
| TTL / 过期 | 内建，过期自动清理 | 无 | 无 | 无 | 无 |
| 目录服务 | DirectoryService（ACL + 健康 + 心跳） | 中心化 NodeRegistry | 无（宿主管理服务端列表） | /.well-known 发现 | 无标准目录 |
| 健康检查 | set_health / heartbeat 内建 | 无 | 无 | 无 | 无 |
| 网络解析 | entity_id → Card → RemoteFPClient（含重试/熔断） | 无 | 无 | 无标准解析器 | 无 |

**本质区别**：Agent Protocol 所有节点注册到一个中心 NodeRegistry，挂了全挂。FP 每个节点自带 `/.well-known` 端点 + Directory 做索引，任何人可独立验证卡片真伪。

**最匹配场景**：跨组织服务发现、Agent 市场、去中心化协作网络、多区域高可用部署。

---

## 二、治理系统（Governance）

### 2.1 策略钩子 — 四道门禁

```python
class PolicyHook(str, Enum):
    PRE_INVOKE       = "PRE_INVOKE"       # 执行操作前
    PRE_ROLE_CHANGE  = "PRE_ROLE_CHANGE"  # 修改角色/权限前
    PRE_SETTLE       = "PRE_SETTLE"       # 结算前
    POST_EVENT_AUDIT = "POST_EVENT_AUDIT" # 事件产生后审计
```

**每次决策的输入输出**：

```python
@dataclass
class PolicyContext:
    hook: PolicyHook             # 哪个钩子触发
    actor_entity_id: str         # 谁在操作
    session_id: str | None       # 在哪个会话
    activity_id: str | None      # 在哪个活动
    operation: str | None        # 什么操作
    payload: dict                # 任意上下文数据

@dataclass
class PolicyDecision:
    allowed: bool                # 允许/拒绝
    reason: str                  # 原因说明
    policy_ref: str | None       # 引用了哪条策略
    details: dict                # 附加信息
    decision_id: str             # "dec-{uuid}" 唯一追踪 ID
```

**策略引擎接口（可插拔）**：

```python
class PolicyEngine(Protocol):
    def evaluate(self, context: PolicyContext) -> PolicyDecision: ...

# 默认实现：全部放行，但记录每一次决策
class AllowAllPolicyEngine:
    def evaluate(self, ctx: PolicyContext) -> PolicyDecision:
        return PolicyDecision(
            allowed=True,
            reason=f"default-allow:{ctx.hook.value.lower()}"
        )
```

### 2.2 ProvenanceRecord — 不可变审计轨迹

```python
@dataclass
class ProvenanceRecord:
    record_id: str               # "prov-{uuid}"
    subject_refs: list[str]      # 涉及的对象（session/activity/entity）
    policy_refs: list[str]       # 依据的策略
    outcome: str                 # "allowed" / "denied"
    signer_ref: str              # 签名者（如 fp:system:policy-engine）
    timestamp: datetime
    metadata: dict               # decision_id, reason, hook
```

**关键点**：即使用默认的 AllowAllPolicyEngine，每次决策都会生成 `decision_id`，可用于审计追踪。生产环境替换为自定义策略引擎即可实现细粒度权限控制。

### 2.3 治理执行流程（在 Activity 生命周期中）

```text
客户端发起 activity.start(operation="translate", input={...})
       │
       ▼
[PRE_INVOKE 策略门禁]
  → PolicyEngine.evaluate(PolicyContext(
      hook=PRE_INVOKE,
      actor=caller_entity_id,
      operation="translate",
      payload=input
    ))
  → 如果 denied → 拒绝执行，返回 PolicyDecision.reason
  → 如果 allowed → 继续
       │
       ▼
[幂等性检查] → IdempotencyGuard.check(key, fingerprint)
  → 命中缓存 → 直接返回之前的结果
  → key 相同但 fingerprint 不同 → 抛出 CONFLICT
  → 未命中 → 继续执行
       │
       ▼
[执行] → dispatch_engine 路由到 handler
       │
       ▼
[POST_EVENT_AUDIT] → 记录事件 + 审计追踪
       │
       ▼
[PRE_SETTLE] → 如果涉及结算，再过一道策略
```

### 2.4 治理能力对比

| 能力 | FP | Agent Protocol | MCP | A2A | ACP |
|------|-----|----------------|-----|-----|-----|
| 策略钩子 | 4 种（PRE_INVOKE / PRE_SETTLE / PRE_ROLE_CHANGE / POST_EVENT_AUDIT） | 无 | 无（宿主侧护栏，非协议级） | 无标准钩子 | 无 |
| 策略引擎 | 可插拔 Protocol 接口 | 无 | 宿主自定义 | 无 | 无 |
| 决策记录 | ProvenanceRecord（allow/deny 都记录，含 decision_id） | 无 | 无 | 无 | 无 |
| 审计导出 | export_audit_bundle（事件 + 溯源 + 收据 + 结算） | 无 | 无 | 无 | 无 |
| 门禁语义 | PRE_* = 操作执行前必须通过 | 无 | 无 | 无 | 无 |

**最匹配场景**：受监管行业（金融/医疗/政务）、需要外部审计的企业流程、高风险操作审批（人在回路）、合规导出。

---

## 三、经济系统（Economy）

FP 的经济系统是一条完整的 **计量 → 凭证 → 结算 → 争议** 链路：

```text
MeterRecord → Receipt → Settlement → Dispute
   计量          凭证       结算        争议
```

### 3.1 计量（Meter）

```python
@dataclass
class MeterRecord:
    meter_id: str               # "meter-{uuid}"
    subject_ref: str            # 被计量的对象（如 "activity-xxx"）
    unit: str                   # 计量单位（token / ms / byte / call / custom）
    quantity: float             # 数量（≥0）
    metering_policy_ref: str    # 依据哪条计量策略
    metered_at: datetime        # 计量时间
    metadata: dict              # 附加数据
```

### 3.2 收据（Receipt）— 带密码学签名

```python
@dataclass
class Receipt:
    receipt_id: str             # "rcpt-{uuid}"
    activity_id: str            # 关联的活动
    provider_entity_id: str     # 服务提供方
    meter_records: list[MeterRecord]  # 包含的计量记录（≥1）
    integrity_proof: str        # 密码学签名
    created_at: datetime
```

**签名机制**：

```text
issue(activity_id, provider_entity_id, meter_records):
  1. 构造 canonical payload:
     body = {activity_id, provider_entity_id, meters: [{...}]}
     json.dumps(body, sort_keys=True, separators=(",",":"))

  2. 签名（二选一，运行时自动选择最强可用）:
     - Ed25519: sign(private_key, canonical_bytes) → base64url
       → integrity_proof = "ed25519:{key_ref}:{signature}"
     - HMAC-SHA256: hmac(secret, canonical_bytes) → hex
       → integrity_proof = "hmac-sha256:{signature}"

verify(receipt):
  1. 重新构造 canonical payload
  2. 解析 integrity_proof 前缀确定算法
  3. Ed25519: 用 public_keys[key_ref] 验签
     HMAC: 用 shared secret 重新计算并比对
  4. 返回 True/False
```

**关键设计**：Receipt 是不可篡改的执行凭证。任何一方都可以独立验证：这个活动确实消耗了这些资源，是由这个提供方签名的。

### 3.3 结算（Settlement）

```python
@dataclass
class Settlement:
    settlement_id: str          # "stl-{uuid}"
    receipt_refs: list[str]     # 引用哪些收据（≥1）
    settlement_ref: str         # 外部结算引用（如 "payment://stripe/charge-xxx"）
    status: SettlementStatus    # PENDING → CONFIRMED / REJECTED / DISPUTED
    amount: float | None        # 金额
    currency: str | None        # 货币
    created_at: datetime

class SettlementStatus(str, Enum):
    PENDING   = "pending"
    CONFIRMED = "confirmed"
    REJECTED  = "rejected"
    DISPUTED  = "disputed"
```

### 3.4 争议（Dispute）

```python
@dataclass
class Dispute:
    dispute_id: str              # "dsp-{uuid}"
    target_ref: str              # 争议对象（receipt / settlement 等）
    reason_code: str             # 标准化争议原因码
    claimant_entity_id: str      # 提出争议的实体
    evidence_refs: list[str]     # 证据引用列表
    status: str = "open"         # open → closed
    created_at: datetime
```

### 3.5 经济能力对比

| 能力 | FP | Agent Protocol | MCP | A2A | ACP | UCP |
|------|-----|----------------|-----|-----|-----|-----|
| 计量（MeterRecord） | 内建（5 种标准单位 + custom） | 无 | 无 | 无 | 无 | 无 |
| 签名收据（Receipt） | 内建（Ed25519 / HMAC-SHA256） | 无 | 无 | 无 | 无 | 部分（商务凭证） |
| 结算生命周期 | PENDING→CONFIRMED/REJECTED/DISPUTED | 无 | 无 | 无 | 无 | 有（checkout 流） |
| 结算策略门禁 | PRE_SETTLE 钩子 | 无 | 无 | 无 | 无 | 无 |
| 争议工作流 | Dispute（reason_code + evidence_refs） | 无 | 无 | 无 | 无 | 无 |
| 账本无关性 | settlement_ref 自由格式 | — | — | — | — | 绑定支付处理器 |

**最匹配场景**：Agent 服务市场（按量计费）、跨组织采购与合同履约、多方成本分摊、需要争议解决的商业交易。

---

## 四、安全体系（Security）

### 4.1 安全栈

```text
层级 5：策略门禁 ────── PolicyEngine（语义级：是否允许此操作？）
层级 4：授权 ────────── ACLAuthorizer（资源级：是否有权访问？）
层级 3：认证 ────────── JWTAuthenticator / StaticToken（身份级：你是谁？）
层级 2：数据完整性 ──── Ed25519 / HMAC-SHA256（载荷级：数据被篡改了吗？）
层级 1：传输安全 ────── mTLS / TLS 1.2+（通道级：通信被窃听了吗？）
```

### 4.2 密码学原语复用

同一套 Ed25519 密钥同时服务三个子系统：

| 用途 | 签名对象 | 验证方 |
|------|----------|--------|
| 联邦身份 | Server Card | 任何持有公钥的参与者 |
| 经济凭证 | Receipt | 消费方 / 审计员 / 仲裁方 |
| （扩展） | FPEvent | 观察者 / 审计员 |

### 4.3 安全能力对比

| 能力 | FP | Agent Protocol | MCP | A2A | ACP |
|------|-----|----------------|-----|-----|-----|
| JWT 认证 | 内建 HS256（含 claims 验证） | 无 | OAuth 2.1（传输层可选） | Auth schemes（扩展点） | 无标准 |
| 非对称签名 | Ed25519（卡 + 收据 + 扩展） | 无 | 无 | 无 | 无 |
| 对称签名 | HMAC-SHA256 | 无 | 无 | 无 | 无 |
| mTLS | 内建配置生成器（TLS 1.2+） | 无 | 无 | 无 | 无 |
| ACL 授权 | (action, resource) → principal 映射 | 无 | 宿主侧定义 | 无标准 | 无 |
| 策略级安全 | PolicyEngine（业务语义级授权） | 无 | 无 | 无 | 无 |

**最匹配场景**：零信任部署、跨组织 mTLS 通信、需要多层纵深防御的企业环境、收据不可否认的商业场景。

---

## 五、可观测性（Observability）

### 5.1 事件溯源

```python
@dataclass
class FPEvent:
    event_id: str               # 全局唯一
    event_type: str             # 如 "activity.started", "receipt.issued"
    session_id: str             # 关联会话
    producer_entity_id: str     # 事件生产者
    activity_id: str | None     # 关联活动
    trace_id: str | None        # 分布式追踪 ID
    causation_id: str | None    # 因果链 ID
    payload: dict               # 事件载荷
    policy_ref: str | None      # 关联策略
    evidence_refs: list[str]    # 证据引用
```

### 5.2 核心能力

| 能力 | 说明 |
|------|------|
| 事件溯源 | 完整的状态变更历史，不记录快照，只记录事件 |
| 游标重放 | 任意时间点回放：`replay_from(stream_key, last_event_id, limit)` |
| ACK 语义 | 显式确认消费：`ack(stream_id, event_ids)` |
| 断线重连 | `resubscribe(stream_id, last_acked_id)` 从安全点继续 |
| 背压控制 | 窗口大小限制未 ACK 事件数，超限拒绝投递 |
| 因果链 | `trace_id` 跨服务关联，`causation_id` 事件间因果追踪 |

### 5.3 可观测性对比

| 能力 | FP | Agent Protocol | MCP | A2A | ACP |
|------|-----|----------------|-----|-----|-----|
| 事件溯源 | 内建（FPEvent + EventStore） | 无 | 无 | SSE 流式状态更新 | 无 |
| 游标重放 | 内建（cursor-based） | 无 | 无 | 无 | 无 |
| ACK 确认 | 内建（显式 ACK + 背压） | 无 | 无 | 无 | 无 |
| 分布式追踪 | trace_id + causation_id + span_id | 无 | 无 | 无 | 无 |
| 审计导出 | audit_bundle（事件+溯源+收据+结算） | 无 | 无 | 无 | 无 |

**最匹配场景**：合规审计、事故调查、灾难恢复、实时监控、A/B 策略测试（事件重放）。

---

## 六、可插拔存储抽象

FP 将存储抽象为 Protocol 接口，运行时可按需替换：

### 6.1 存储后端

| 后端 | 适用场景 | 状态 |
|------|----------|------|
| InMemory | 开发 / 测试 / 单元测试 | 已实现 |
| SQLite | 单机生产 / 持久化 | 已实现 |
| Redis | 分布式生产 / 高吞吐 | 预留接口 |

### 6.2 统一的 Store Protocol 接口

```text
EntityStore       → put / get / list
OrganizationStore → put / get / list
MembershipStore   → put / get / list / list_by_org / list_by_member
SessionStore      → put / get / list
ActivityStore     → put / get / list
EventStore        → append / replay_from
ReceiptStore      → put / get / list / list_page
SettlementStore   → put / get / list / list_page
DisputeStore      → put / get / list / list_page
ProvenanceStore   → put / list / list_page
```

### 6.3 统一的 cursor-based 分页

所有 `list_page` 方法统一签名：

```python
def list_page(*, limit: int = 100, cursor: str | None = None) -> tuple[list[T], str | None]:
    ...
```

返回 `(当前页数据, 下一页游标)`，游标为 `None` 表示已到末页。

### 6.4 存储能力对比

| 能力 | FP | Agent Protocol | MCP | A2A | ACP |
|------|-----|----------------|-----|-----|-----|
| 存储抽象接口 | 10 种 Store Protocol | 无 | 无 | 无 | 无 |
| 多后端支持 | InMemory + SQLite + Redis（预留） | 无 | 无 | 无 | 无 |
| 统一分页 | cursor-based list_page | 无 | 无 | 无 | 无 |
| 事件持久化 | EventStore（append + replay_from） | 无 | 无 | 无 | 无 |

**最匹配场景**：需要持久化的生产部署、需要从测试无缝切换到生产的团队、未来横向扩展到 Redis 集群。

---

## 七、完整链路示意：Agent A 请求 Agent B 执行翻译任务

```text
1. [联邦发现]
   NetworkResolver.resolve("agent-b")
   → Directory 返回 FPServerCard(rpc_url=...)
   → RemoteFPClient 建立连接（含重试 + 熔断）

2. [治理门禁]
   PRE_INVOKE → PolicyEngine.evaluate({
     actor="agent-a", operation="translate", hook=PRE_INVOKE
   })
   → allowed=True, decision_id="dec-xxx"
   → ProvenanceRecord 写入

3. [幂等性]
   IdempotencyGuard.check(key="translate-doc-42", fingerprint=sha256(input))
   → 未命中，继续

4. [执行]
   Agent B 执行翻译 → 返回结果
   → Activity 状态：SUBMITTED → WORKING → COMPLETED

5. [计量]
   meter_service.record(
     subject_ref="activity-001",
     unit="token", quantity=3000,
     metering_policy_ref="policy/translation-pricing"
   )

6. [签名收据]
   receipt_service.issue(
     activity_id="activity-001",
     provider_entity_id="agent-b",
     meter_records=[token_meter_record]
   )
   → integrity_proof = "ed25519:{key_ref}:{signature}"
   → 发出 "receipt.issued" 事件

7. [结算]
   PRE_SETTLE → PolicyEngine.evaluate({hook=PRE_SETTLE, ...})
   → ProvenanceRecord 写入
   settlement_service.create(
     receipt_refs=["rcpt-001"], amount=0.015, currency="USD",
     settlement_ref="payment://stripe/charge-xxx"
   )
   → status = PENDING → settlements_confirm() → CONFIRMED

8. [如有争议]
   Agent A: dispute_service.open(
     target_ref="rcpt-001",
     reason_code="OVERCHARGE",
     claimant_entity_id="agent-a",
     evidence_refs=["meter-001"]
   )
   → 结构化审查 → close(status="resolved")
```

---

## 八、总结：协议定位速查

```text
┌──────────────────────────────────────────────────────────────┐
│ MCP   → "把工具接进来"（模型 ↔ 工具的标准接口）              │
│ A2A   → "把任务发出去"（Agent ↔ Agent 的协作协议）           │
│ ACP   → "把消息传出去"（Agent 间轻量通信）                   │
│ UCP   → "把交易做出去"（Agent 商务结账流程）                 │
│ FP    → "把责任链闭起来"                                     │
│         谁做的 → 凭什么做 → 花了多少 → 出问题怎么追责        │
└──────────────────────────────────────────────────────────────┘
```

**FP 不取代任何执行层协议**。它在 MCP/A2A/ACP 之上提供统一的控制平面：

```text
执行效率（MCP / A2A / ACP）
        +
责任闭环（FP：治理 + 经济 + 联邦 + 安全 + 可观测 + 存储）
        =
可规模化的 Agent 生产系统
```
