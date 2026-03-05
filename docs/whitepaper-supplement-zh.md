# 基础协议白皮书补充：设计哲学、价值分析与技术规范

> 本文档是 **Foundation Protocol（FP）白皮书**的补充，分为两部分：  
> **第一部分（§1–§7）** 从更高维度阐述 FP 各子系统的设计动机、核心价值和所支撑的场景；  
> **第二部分（附录 C–J）** 给出白皮书中以概念方式提及、但未展开描述的技术规范与实现细节。  
> 建议第一部分作为白皮书正文的扩展章节，第二部分作为**附录 C–J** 集成到正式版本中。

---

# 第一部分：设计哲学与价值分析

## 1. 核心命题：AI 社会需要什么样的协议基底

白皮书第 1.3 节提出了一个关键观察：**自主系统反复收敛于四个意图——交换信息、协调工作、交易资源、协商冲突**。现有协议（MCP、A2A、A2UI、DIDComm、ANP、UCP）各自覆盖了这个空间的切片，但始终缺少一个共享的"地基层"，将身份、组织、证据和经济统一起来。

FP 的参考实现揭示了一个比白皮书概念描述更具体的设计主张：

> **当自主实体大规模协作时，"执行"变得廉价，真正稀缺的是"验证"和"问责"。协议的价值不在于让事情发生得更快，而在于让发生的事情可以被解释、可以被审计、可以被争议。**

这一主张贯穿了 FP 六大子系统的设计：经济系统让价值交换可证明，治理系统让决策可追溯，联邦系统让发现可信赖，安全体系让通信可验证，可观测性让历史可重放，可靠性让操作可恢复。下面逐一展开。

---

## 2. 经济系统：为什么在协议层内建计量与结算

### 2.1 设计动机

**问题**：当智能体代表用户进行购买、调用付费 API 或消耗共享资源时，"谁欠谁多少"的问题不可避免。如果经济逻辑完全留给应用层，每个集成方都会重新发明自己的计费方式——私有日志、不可互操作的收据、无法争议的账单。

**洞察**：FP 观察到，**经济系统不是"支付"问题，而是"证据"问题**。关键不在于钱怎么转，而在于：
- 用量能否被客观归因（MeterRecord）
- 用量证明能否被第三方验证（Receipt 签名）
- 结算是否经过策略门禁（Settlement + PRE_SETTLE）
- 分歧是否有结构化的解决路径（Dispute）

### 2.2 核心设计价值

**（一）账本无关性**

FP 刻意不绑定任何支付轨道——Settlement 的 `settlement_ref` 是一个自由格式的外部引用（`payment://stripe/...`、`bitcoin://...`、`internal://ledger/...`）。这意味着：
- 传统银行系统、加密货币、企业内部账本、甚至以物易物，都可以作为结算后端
- FP 的价值在于**收据和争议的标准化**，而不是支付执行本身
- 这避免了"另一个支付协议"的定位，使 FP 与 UCP 等专业商务协议形成互补而非竞争

**（二）签名凭证的不可否认性**

Receipt 的 `integrity_proof` 采用 Ed25519 非对称签名（或 HMAC-SHA256 回退），对确定性序列化的载荷进行签名。这带来一个关键属性：**服务提供方签发的收据，消费方可以独立验证，且提供方事后无法否认**。这在多方参与的商业场景中至关重要——审计员、监管机构、争议仲裁方都可以验证收据的真实性，而不需要信任任何单一参与方。

**（三）结算的策略门禁**

Settlement 创建时必须通过 `PRE_SETTLE` 策略检查。这意味着组织可以在协议层强制执行财务控制——预算上限、授权审批、合规检查——而不是依赖应用代码中的 if-else。

### 2.3 支撑的典型场景

| 场景 | 经济系统如何支撑 |
|------|-----------------|
| **智能体按量付费** | Agent A 调用 Agent B 的翻译服务 → MeterRecord（1000 tokens）→ Receipt（B 签名）→ Settlement（B 提交结算） |
| **多方成本分摊** | 组织内 5 个 Agent 共同完成任务 → 每个 Agent 产生 MeterRecord → 各自的 Receipt → 统一 Settlement（组织支付，按 meter 分摊） |
| **服务争议** | 消费者认为被多收费 → Dispute（reason_code="overcharge"，evidence_refs=[receipt_id]）→ 结构化审查 → 关闭 |
| **采购合规审计** | 审计员导出 audit_bundle → 检查所有 Receipt 签名 → 验证 Settlement 是否通过 PRE_SETTLE → 追溯决策理由 |
| **智能体市场** | 拍卖会话 → 投标作为事件 → 中标者的 Receipt → Settlement → 若有争议，Dispute 工作流介入 |

### 2.4 与白皮书的关系

白皮书第 2.3 节和 3.3–3.4 节以概念方式提到了经济原语，但没有解释**为什么选择四阶段链路**、**为什么收据需要签名**、**为什么结算需要策略门禁**。以上分析填补了这些"为什么"的空白。

---

## 3. 治理系统：为什么策略和溯源是一等公民

### 3.1 设计动机

**问题**：当智能体自主决策并代替人类行动时，出错的后果不再是"程序崩溃"，而可能是"未经授权的资金转移"、"违规的数据访问"或"不可逆的业务决策"。传统的日志系统记录了"发生了什么"，但无法回答"为什么被允许发生"——这正是问责所需要的。

**洞察**：FP 的治理系统基于一个核心理念：**每一个关键决策都应该在发生时就留下结构化的证据，而不是事后从非结构化日志中重建**。这意味着：
- 策略检查不是可选的中间件，而是操作流程的必经之路（门禁语义）
- 决策记录不是附加的日志行，而是协议级的不可变溯源（ProvenanceRecord）
- 审计不是事后拼凑，而是随时可导出的结构化包

### 3.2 核心设计价值

**（一）门禁语义（PRE_* 钩子）**

`PRE_INVOKE`、`PRE_ROLE_CHANGE`、`PRE_SETTLE` 的命名不是偶然的——`PRE_` 前缀表达了一个强约束：**操作在通过策略检查之前不会执行**。这和传统的"事件监听→日志记录"有本质区别：

```
传统方式：操作执行 → 事后检查日志 → 发现问题 → 为时已晚
FP 方式 ：策略检查 → 允许/拒绝 → (允许时) 执行 → 全程有据
```

门禁语义的价值在于**将问题从"事后发现"前移到"事前阻止"**。

**（二）双向溯源（allow 和 deny 都记录）**

GovernanceModule 的一个关键设计选择是：**无论策略决策的结果是允许还是拒绝，都会生成 ProvenanceRecord**。这意味着：

- **允许的操作有据可查**：审计员可以追问"这笔结算是依据什么策略、在什么时间被允许的"
- **拒绝的操作也有据可查**：管理员可以分析"为什么某个智能体的请求被拒绝，策略是否过于严格"
- 形成完整的决策历史，而不仅是成功操作的日志

**（三）可插拔的策略引擎**

PolicyEngine 被设计为 Protocol（接口），而不是具体实现。FP 提供一个 `AllowAllPolicyEngine` 作为默认值——这不是因为安全不重要，而是因为：

- 允许团队从零策略开始，**渐进式**地增加约束
- 不同部署环境可以插入完全不同的策略逻辑（规则引擎、ML 模型、外部合规服务）
- 策略的复杂度由部署方决定，协议只保证"策略检查总会发生"

### 3.3 支撑的典型场景

| 场景 | 治理系统如何支撑 |
|------|-----------------|
| **高风险操作审批** | 资金转移操作触发 PRE_INVOKE → 策略引擎检查 `approved_by` → 无人类审批则拒绝 → ProvenanceRecord 记录拒绝原因 |
| **角色变更审计** | 管理员授予新成员 admin 角色 → PRE_ROLE_CHANGE → 策略检查权限层级 → 允许/拒绝 → 完整决策记录 |
| **合规导出** | 监管机构要求审计 → export_audit_bundle(session_id) → 获得事件、溯源、收据、结算的完整包 → 离线审查 |
| **策略演化** | 团队发现现有策略过严 → 分析 ProvenanceRecord 中的 deny 记录 → 调整策略 → 新策略的决策同样被记录 |
| **跨组织合规** | 组织 A 的 Agent 与组织 B 的 Agent 协作 → 各自的策略引擎独立评估 → ProvenanceRecord 分别记录 → 审计时可交叉验证 |

### 3.4 与白皮书的关系

白皮书第 2.4 节将监管与监督描述为一个"平面"，强调了"证据在扩展时变得廉价"的经济学动机。但白皮书没有解释**门禁语义的具体设计**、**为什么 allow 也要记录**，以及**可插拔策略引擎如何实现渐进式采用**。

---

## 4. 联邦发现：为什么需要去中心化的身份与路由

### 4.1 设计动机

**问题**：当智能体数量从几个增长到成千上万、分布在不同组织和地理位置时，它们如何找到彼此？两种极端方案都有缺陷：

- **中心化目录**：简单高效，但创造了单点故障和权力集中（谁控制目录，谁控制网络）
- **完全去中心化**（如纯 P2P）：抗审查，但发现效率低、引导复杂

**洞察**：FP 选择了一条中间道路——**联邦制**。每个 FP 服务自主发布签名身份卡，通过可信赖但非唯一的目录服务互相发现。这类似于 email 的联邦架构（每个域名运行自己的邮件服务器，通过 DNS 互相发现），而不是中心化社交网络或纯去中心化区块链。

### 4.2 核心设计价值

**（一）签名身份卡的不可伪造性**

Server Card 使用 Ed25519 签名，确保：
- **身份声明不可伪造**：攻击者无法冒充合法服务
- **过期自动失效**：TTL 机制确保过时的身份信息不会永久存在
- **确定性序列化**：跨实现的一致验证（Go 验证 Python 签的卡，或反过来）

**（二）目录服务的分层信任**

DirectoryService 的 ACL（访问控制列表）机制意味着：
- 私有目录：只有授权方可以发布和查找（适合企业内网）
- 半公开目录：任何人可查找，但只有已知方可发布（适合联盟）
- 公开目录：完全开放（适合开放网络）

这种灵活性让 FP 联邦可以适应从"三个 Agent 的内部团队"到"全球开放市场"的所有规模。

**（三）健康检查与自动清理**

目录服务内建了心跳和健康检查机制：
- 心跳刷新 TTL，保持卡的有效性
- 健康状态标记（healthy/unhealthy），支持在解析时过滤不健康的服务
- 过期卡在解析时自动删除

这确保了目录始终反映网络的**当前状态**，而不是历史快照。

### 4.3 支撑的典型场景

| 场景 | 联邦发现如何支撑 |
|------|-----------------|
| **跨组织 Agent 协作** | 组织 A 的 Agent 需要组织 B 的翻译服务 → 从联邦目录 resolve("fp:agent:translator") → 获取 Server Card → 验证签名 → 建立 RPC 连接 |
| **服务市场** | 多个翻译 Agent 发布 Server Card 到公共目录 → 消费者列出所有翻译 Agent → 根据 capabilities 选择 → 连接并协商 |
| **高可用部署** | Agent 服务在 3 个区域部署 → 每个实例发布 Server Card → 健康检查标记故障实例 → 解析自动跳过不健康节点 |
| **零信任发现** | 从未见过的 Agent 请求发现 → 目录返回 Server Card → 验证 Ed25519 签名 → 检查过期 → 确认 capabilities → 决定是否信任 |
| **企业内部联邦** | 公司的工程、法务、财务部门各自运行 FP 服务 → 私有目录汇聚 → 部门间 Agent 可互相发现但对外隐蔽 |

### 4.4 与白皮书的关系

白皮书第 2.2 节提到了"发现钩子"和"寻址"，第 2.5 节提到了"配置文件绑定"，但几乎没有描述联邦制的具体架构——Server Card 的签名流程、目录服务的 ACL 和 TTL 管理、三层解析架构。联邦发现是 FP 从"概念协议"走向"可部署基础设施"的关键一环。

---

## 5. 安全体系：为什么安全必须是协议原语而非外挂

### 5.1 设计动机

**问题**：传统 Web 服务的安全通常由基础设施层（TLS、API Gateway、WAF）提供，应用层通过中间件集成。但智能体系统面临一个独特挑战：**智能体同时是服务消费者和服务提供者，是代码执行者和被执行者**。微软安全团队将此描述为"具有持久特权的不受信任代码执行"。

**洞察**：在智能体系统中，安全不能是"加在外面的一层"，而必须与协议深度集成，因为：
- 身份不仅用于认证，还用于策略评估和溯源记录
- 签名不仅用于传输安全，还用于经济凭证的不可否认性
- 授权不仅用于访问控制，还用于委托范围的约束

### 5.2 核心设计价值

**（一）多层防御纵深**

FP 的安全栈不是单一机制，而是五层纵深：

```
层级 5：策略门禁 ────── PolicyEngine（语义级安全：是否允许此操作？）
层级 4：授权 ────────── ACLAuthorizer（资源级安全：是否有权访问？）
层级 3：认证 ────────── JWTAuthenticator（身份级安全：你是谁？）
层级 2：数据完整性 ──── Ed25519 / HMAC（载荷级安全：数据被篡改了吗？）
层级 1：传输安全 ────── mTLS / TLS 1.2+（通道级安全：通信被窃听了吗？）
```

每一层解决不同层面的安全问题，组合起来形成完整的防御。

**（二）密码学原语的复用**

FP 的 Ed25519 实现同时服务于三个子系统：
- **联邦发现**：Server Card 签名 → 身份不可伪造
- **经济系统**：Receipt 签名 → 执行证明不可否认
- **（未来扩展）**：事件签名 → 事件溯源不可篡改

这种复用不仅减少了代码复杂度，更重要的是**建立了统一的信任根**——如果你信任一个实体的公钥，你就可以验证它签发的身份卡、收据和事件。

**（三）零信任就绪**

mTLS 的内建支持意味着 FP 可以部署在零信任网络中——每个 Agent 都需要证书，每次通信都双向验证。这与传统的"内网信任"模型形成对比，更适合跨组织的智能体协作。

### 5.3 支撑的典型场景

| 场景 | 安全体系如何支撑 |
|------|-----------------|
| **服务间调用** | Agent A 调用 Agent B → mTLS 建立安全通道 → JWT 认证身份 → ACL 检查权限 → PolicyEngine 评估业务策略 |
| **受监管工作流** | 医疗 Agent 访问患者数据 → mTLS + JWT 身份验证 → ACL 检查数据访问权限 → PRE_INVOKE 检查 HIPAA 合规策略 |
| **多方收据验证** | 审计员收到 Receipt → 从 integrity_proof 提取 key_ref → 获取提供方公钥 → Ed25519 验签 → 确认未被篡改 |
| **开放网络安全** | 未知 Agent 请求连接 → 验证 Server Card 签名 → 检查过期 → 分配最低权限 → 后续操作受策略约束 |

### 5.4 与白皮书的关系

白皮书多次提到"安全是协议原语"（第 2.4 节）和"隔离、限定范围的身份和持续监控"（第 1 节引用微软安全指南），但没有给出具体的安全栈设计。FP 的实现表明，安全不是一个独立的模块，而是渗透在联邦（签名卡）、经济（签名收据）和治理（策略门禁）中的**横切关注点**。

---

## 6. 可观测性：为什么事件溯源是默认而非选项

### 6.1 设计动机

**问题**：当多个智能体在一个会话中并发执行时，传统的请求-响应日志无法回答"过去到底发生了什么、为什么"。更深层的问题是：智能体的行为具有**长时运行**和**非确定性**的特点——一个智能体可能在等待人类审批时暂停 3 小时，然后在深夜恢复执行。传统的 RPC 追踪对此无能为力。

**洞察**：FP 选择**事件溯源**（Event Sourcing）作为可观测性的基础，而不是传统的状态快照+日志。核心理念是：**不记录系统的当前状态，而记录导致当前状态的所有事件**。这使得：
- 任何时间点的状态都可以通过重放事件**精确重建**
- 因果关系通过 `causation_id` 链条**显式建模**
- 分布式追踪通过 `trace_id` **跨服务关联**

### 6.2 核心设计价值

**（一）游标重放：时间旅行的能力**

EventEngine 的游标机制支持从任意时间点重放事件。这不仅是调试工具，更是一种**运行时能力**：

- **断线重连**：消费者离线后恢复时，从上次 ACK 的位置继续读取，不丢失任何事件
- **新观察者加入**：新的审计员或监控器可以从任意历史点开始回放，获取完整上下文
- **场景重现**：出现问题时，可以精确重放导致问题的事件序列，无需猜测

**（二）ACK 语义：可靠消费的保障**

FP 的事件消费采用显式 ACK 模式——消费者读取事件后，必须通过 `fp/events.ack` 确认已处理。这带来两个重要保障：

- **至少一次投递**：未被 ACK 的事件可以被重新读取
- **背压控制**：当未 ACK 事件超过窗口大小时，系统拒绝投递新事件，防止消费者被淹没

**（三）Envelope 的因果链**

每个 Envelope 携带 `trace_id` 和 `causation_id`。当从父 Envelope 派生子 Envelope 时，`trace_id` 被继承，`causation_id` 指向父消息。这在智能体系统中尤其重要——当 Agent A 调用 Agent B，B 又调用 Tool C 时，整个调用链可以通过因果链完整追溯。

### 6.3 支撑的典型场景

| 场景 | 可观测性如何支撑 |
|------|-----------------|
| **分布式调试** | 用户投诉"旅行预订失败" → 用 trace_id 追溯 → 发现 Agent B 在调用酒店 API 时超时 → 因果链显示是 Agent A 传入了无效日期 |
| **合规审计** | 监管要求回答"这笔交易的完整决策过程" → 重放 session 的所有事件 → 每个策略决策都有 ProvenanceRecord → 每笔费用都有 Receipt |
| **实时监控** | 运维团队订阅事件流 → 背压控制确保监控不被大量事件淹没 → 关键事件触发告警 |
| **灾难恢复** | 服务重启后，从持久化的 EventStore 重放所有事件 → 精确重建系统状态 → 无数据丢失 |
| **A/B 测试** | 录制一段真实事件序列 → 在不同策略配置下重放 → 对比决策结果差异 |

### 6.4 与白皮书的关系

白皮书第 2.3 节提到"事件和流提供排序、关联和背压"，第 2.6 节提到"将证据视为一等输出"。但白皮书没有解释**为什么选择事件溯源而不是状态快照**、**ACK 语义如何保证可靠消费**，以及**游标重放如何实现时间旅行**。

---

## 7. 可靠性：为什么协议层需要内建韧性机制

### 7.1 设计动机

**问题**：智能体系统的一个独特特征是**长时运行和高度不确定性**。一个活动可能在等待人类审批、等待外部 API 响应、或等待另一个智能体完成子任务。在这种环境中，传统的"调用-返回-超时"模型是不够的。

**洞察**：FP 在三个层面内建了韧性：

- **语义层**：Activity 的完整状态机确保执行过程可追踪、可中断、可恢复
- **操作层**：IdempotencyGuard 确保重试安全，不会产生副作用
- **传输层**：CircuitBreaker + RetryPolicy 确保瞬时故障自动恢复，持续故障被快速隔离

### 7.2 核心设计价值

**（一）Activity 状态机：建模真实世界的执行过程**

Activity 的 8 种状态不是任意选择，而是对真实世界 AI 工作流的精确建模：

- `INPUT_REQUIRED` 和 `AUTH_REQUIRED` 承认了一个现实：**自主执行经常需要等待外部输入**。旅行预订可能需要用户确认日期，资金转移可能需要管理层审批
- 终态的不可逆性（`COMPLETED`、`FAILED`、`CANCELED`、`REJECTED` 不可再转换）确保了**结果的确定性**——一旦声明完成或失败，就不会被意外修改
- 严格的转换约束防止了**状态空间的混乱**——例如，不能从 `COMPLETED` 跳回 `WORKING`

**（二）幂等性保护：使重试变得安全**

在分布式系统中，重试是不可避免的（网络抖动、超时等）。IdempotencyGuard 的三态逻辑解决了重试的核心问题：

```
相同 key + 相同 fingerprint → 返回缓存结果（安全重放）
相同 key + 不同 fingerprint → 拒绝（检测到冲突）
新 key → 正常执行（首次请求）
```

指纹（fingerprint）是操作参数的确定性哈希，确保只有**完全相同的请求**才会被幂等重放。参数不同但 idempotency_key 相同的请求会被视为冲突——这防止了"客户端 bug 导致用相同 key 发送不同请求"的隐蔽错误。

**（三）熔断器 + 重试：平衡恢复与保护**

CircuitBreaker 和 RetryPolicy 的组合解决了分布式系统中的经典两难：

- **重试太多**：给已经过载的服务施加更多压力 → 雪崩效应
- **重试太少**：瞬时故障没有恢复机会 → 不必要的失败

FP 的解决方案是**分层控制**：RetryPolicy 处理瞬时故障（指数退避 + 随机抖动避免惊群），CircuitBreaker 在连续失败达到阈值时直接熔断（快速失败，不再尝试），恢复超时后进入半开状态试探性重试。

### 7.3 支撑的典型场景

| 场景 | 可靠性机制如何支撑 |
|------|-----------------|
| **人在回路工作流** | Activity 进入 AUTH_REQUIRED → 等待人类审批（可能数小时）→ 审批后回到 WORKING → 继续执行 |
| **网络抖动恢复** | Agent A 调用 Agent B 超时 → RetryPolicy 指数退避重试 → IdempotencyGuard 确保 B 不会重复执行 |
| **服务降级** | 翻译服务持续故障 → CircuitBreaker 熔断 → 调用方立即收到错误（而不是等待超时）→ 恢复超时后自动试探 |
| **客户端重试安全** | 用户点了两次"提交" → IdempotencyGuard 识别重复 → 返回第一次的结果 → 不会产生两笔订单 |
| **长时任务管理** | 数据分析任务运行 2 小时 → Activity 始终处于 WORKING → 中途需要更多数据 → 转入 INPUT_REQUIRED → 数据就绪后恢复 |

### 7.4 与白皮书的关系

白皮书几乎未讨论可靠性（这些不是"白皮书级"的话题），但它们是 FP 从"概念协议"走向"可部署基础设施"的关键差异化因素。在真实的多智能体部署中，没有幂等性保护和熔断器的协议实现是不可用的。

---

## 8. 整体设计哲学：六大子系统如何协同

### 8.1 统一的信任根

六大子系统共享同一套密码学原语（Ed25519 + HMAC-SHA256），这建立了一个**统一的信任根**：

```
Ed25519 密钥对
├── 联邦发现：签名 Server Card → "我是谁"可验证
├── 经济系统：签名 Receipt → "我做了什么"可验证
└── （扩展）：签名 Event → "发生了什么"可验证
```

一旦你信任一个实体的公钥，你就可以验证它参与的所有交互——身份声明、执行凭证和事件历史。

### 8.2 证据脊柱（Evidence Spine）

六大子系统沿着一条"证据脊柱"纵向连接：

```
Activity（状态机约束的执行过程）
  → FPEvent（事件溯源，因果链可追踪）
    → MeterRecord（用量归因）
      → Receipt（签名凭证，不可否认）
        → Settlement（策略门禁后的结算）
          → ProvenanceRecord（每一步决策的审计追踪）
```

这意味着对于任何一个最终结果（如一笔结算），都可以沿证据脊柱**向上追溯**到原始的活动调用，向下钻取到每一条策略决策。白皮书称之为"端到端证据脊柱"，以上是它的具体实现方式。

### 8.3 渐进式采用路径

FP 的子系统被设计为**可独立采用**：

| 采用阶段 | 使用的子系统 | 获得的价值 |
|----------|-------------|-----------|
| **第 1 步：包装现有工具** | 实体注册 + 会话 | 统一身份、基本追踪 |
| **第 2 步：添加事件溯源** | + 事件引擎 | 操作可审计、可重放 |
| **第 3 步：引入策略** | + 治理系统 | 操作受策略约束、决策可追溯 |
| **第 4 步：启用经济** | + 经济系统 | 价值交换可证明、可争议 |
| **第 5 步：联邦化** | + 联邦发现 | 跨组织协作、去中心化发现 |
| **第 6 步：生产加固** | + 可靠性机制 | 幂等性、熔断、重试 |

每一步都增加价值，不要求"全有或全无"的迁移。这正是白皮书第 2.6 节所说的"渐进式采用而不是标志日迁移"。

### 8.4 FP 与现有协议的协作模式

六大子系统的设计使 FP 能够以三种模式与现有协议协作：

| 模式 | 说明 | 示例 |
|------|------|------|
| **包装（Wrap）** | 将现有协议端点注册为 FP 实体 | MCP 工具服务器 → FP Entity (kind=TOOL) |
| **桥接（Bridge）** | FP 作为翻译层映射身份、事件和策略 | A2A Task ↔ FP Activity + FPEvent |
| **嵌入（Embed）** | 一个协议的流程作为另一个的嵌套活动 | UCP 结账嵌入 FP 会话 → 共享证据脊柱 |

这三种模式是白皮书附录 A 提到但未展开的——FP 不要求替换任何现有协议，它在异构栈之间提供**统一的控制平面**。

---

## 9. FP 与其他协议的特性对比

FP 与 MCP、A2A、ACP、Agent Protocol 等在联邦发现、治理、经济、安全、可观测性、存储等维度存在结构性差异。简化的能力表格无法体现这些差异的深度，因此我们将完整的特性展开、代码结构说明与端到端链路分析放在独立文档中：

> **[FP 协议特性分析与多协议对比](../fp-protocol-features-comparison-zh.md)**

以下保留简要的术语约定与速查表格供快速参考。

### 9.1 术语约定（避免歧义）

- **FP**：Foundation Protocol，控制平面导向，强调组织、证据和经济原语。
- **MCP**：Model Context Protocol，工具/资源调用与宿主控制边界导向。
- **A2A**：Agent-to-Agent，任务协作与流式状态交换导向。
- **ACP（泛指）**：本文将 ACP 作为"以消息交换/会话互通为核心的 Agent Communication Protocol 类方案"统称；不同 ACP 实现细节会有差异，因此表格按"常见设计取向"比较。

### 9.2 三大维度能力比较（Economy / Governance / Federation）

| 协议 | Economy（计量→凭证→结算→争议） | Governance（策略门禁+可审计决策） | Federation（身份卡+目录+跨域解析） | 最适配场景 |
|------|---|---|---|---|
| **FP** | **原生内建**：MeterRecord、Receipt（签名）、Settlement 生命周期、Dispute 工作流 | **原生内建**：PRE_INVOKE / PRE_SETTLE / PRE_ROLE_CHANGE + ProvenanceRecord | **原生内建**：Server Card、DirectoryService、NetworkResolver、TTL/健康状态/ACL | 多组织、多角色、可计费、可审计、可争议的生产级 Agent 网络（采购、服务市场、监管流程） |
| **MCP** | **非目标**：不定义结算/争议语义，通常依赖外部计费系统 | **宿主侧治理**：主机可做同意与护栏，但协议层不统一策略审计模型 | **弱联邦**：主要是客户端-服务器工具接入，不以跨组织目录发现为核心 | 单应用内工具编排、模型调用外部工具、开发者本地集成与插件生态 |
| **A2A** | **部分覆盖**：可承载商务任务，但经济凭证/争议闭环通常需外接 | **部分覆盖**：有任务状态与身份/授权扩展点，但策略决策审计未标准化为统一证据对象 | **中等**：有 Agent Card 与发现面，偏任务互操作，不强调目录治理细节 | 跨团队 Agent 任务协作、长任务流式回传、异构 Agent 互通 |
| **ACP（泛指）** | **依实现而定**：常见做法是只定义消息交换，不内建经济闭环 | **依实现而定**：常有消息级权限/会话控制，但较少提供统一审计账本对象 | **依实现而定**：可能支持点对点发现或目录，但跨域治理能力不稳定 | 轻量消息互通、实验性多 Agent 通信、快速协议试验与研究原型 |

> 一句话总结：  
> **MCP 擅长“把工具接进来”**，**A2A 擅长“把任务发出去”**，**FP 擅长“把责任链闭起来”**（谁做的、凭什么做、花了多少、出了问题怎么追责）。

### 9.3 场景-协议适配表（直接用于架构选型）

| 业务场景 | 核心约束 | 推荐协议策略 | 原因 |
|------|---|---|---|
| **企业内 AI 助手调用工具** | 重点是工具可用性、低集成成本 | **MCP 为主，FP 可选包裹** | MCP 上手快；若后续要审计和计费，可逐步用 FP 包裹关键调用 |
| **跨团队 Agent 协同完成长任务** | 任务委派、状态流式更新、异构实现互通 | **A2A 为主，FP 叠加治理层** | A2A 的任务模型成熟；FP 可补策略审计与经济证据 |
| **Agent 服务市场（按调用计费）** | 需要可验证计量、可签名收据、可争议结算 | **FP 为主（可桥接 A2A/MCP）** | FP 原生经济闭环与审计链，最适合商业结算 |
| **受监管行业（金融/医疗/政务）** | 人在回路、审批门禁、外部审计、责任追踪 | **FP 为主，MCP/A2A 作为执行面** | 治理与证据是一等能力，执行协议可作为下层能力承载 |
| **跨组织去中心化协作网络** | 服务发现可信、身份可验证、节点健康治理 | **FP 联邦为主** | Server Card + 目录 + 解析链路完整，且支持 ACL/TTL/健康状态 |
| **研究/原型期的多 Agent 通信实验** | 快速试验、协议灵活、低约束 | **ACP 或 A2A 轻量起步，后期迁移 FP** | 先求快，再在规模化阶段补上治理/经济/审计闭环 |

### 9.4 组合建议（不是二选一）

在真实系统里，更实用的是**分层组合**：

1. **执行层**：MCP（工具调用）+ A2A/ACP（Agent 协作与消息互通）  
2. **控制层**：FP（组织、策略、证据、经济、联邦）  
3. **结果**：保留现有生态兼容性，同时把"可治理、可审计、可结算"统一到协议层

可用一个简化公式理解：

```text
执行效率（MCP/A2A/ACP） + 责任闭环（FP） = 可规模化的 Agent 生产系统
```

---

# 第二部分：技术规范与实现细节

> 以下附录 C–J 给出白皮书中以概念方式提及、但未展开描述的精确技术规范。

---

## 附录 C：实体与组织模型技术规范

白皮书第 2.1 节指出 FP 的实体与信任平面统一了异构参与者，但未详细描述实体类型体系和组织结构的具体建模方式。本附录给出精确的技术规范。

### C.1 实体类型体系（EntityKind）

FP 定义了 8 种一等实体类型，覆盖了 AI 社会中所有可寻址的参与者：

| 类型 | 标识符 | 语义 |
|------|--------|------|
| 智能体 | `AGENT` | 自主行动的 AI 实体 |
| 工具 | `TOOL` | 可调用的功能单元（如 MCP 工具） |
| 资源 | `RESOURCE` | 可读写的数据源 |
| 人类 | `HUMAN` | 自然人参与者 |
| 组织 | `ORGANIZATION` | 由多个实体组成的协作单位 |
| 机构 | `INSTITUTION` | 监管或治理实体 |
| 服务 | `SERVICE` | 长期运行的后台服务 |
| 用户界面 | `UI` | 用户交互终端（如 A2UI 渲染器） |

每个实体实例包含以下核心字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `entity_id` | 标识符 | 全局唯一标识，格式为 `fp:{kind}:{name}` |
| `kind` | EntityKind | 上述 8 种之一 |
| `label` | 字符串 | 人类可读名称 |
| `version` | 字符串 | 实体版本号 |
| `capabilities` | 列表 | 能力声明列表（渐进式披露） |
| `metadata` | 字典 | 扩展元数据 |

### C.2 组织模型（Organization）

组织是一种特殊的实体（`kind = ORGANIZATION`），拥有自己的治理策略和成员体系：

```
Organization
├── organization_id: 标识符
├── entity: Entity (kind=ORGANIZATION)
├── governance: OrganizationGovernance
│   ├── policy_refs: [策略引用列表]  ← 至少一个
│   └── role_catalog: [角色目录]     ← 至少一个
└── created_at: 时间戳
```

**设计要点**：组织的 `governance` 字段强制要求 `policy_refs`（策略引用）和 `role_catalog`（角色目录）均非空，确保任何组织从创建之初即具备治理约束。

### C.3 成员资格（Membership）

成员资格表达"谁属于哪个组织、扮演什么角色"：

```
Membership
├── membership_id: 标识符
├── organization_id: 组织引用
├── member_entity_id: 成员实体引用
├── roles: {角色集合}
├── status: MembershipStatus (ACTIVE | SUSPENDED | REVOKED)
└── delegations: [Delegation 列表]
```

成员资格的生命周期通过状态枚举管理：
- **ACTIVE**：正常活跃
- **SUSPENDED**：暂停（可恢复）
- **REVOKED**：已撤销（不可恢复）

### C.4 委托模型（Delegation）

委托是 FP 中"谁能做什么"的一等建模，将权限范围化和约束化：

```
Delegation
├── scope: [作用域列表]          ← 如 ["economy:settle", "activity:invoke"]
├── constraints: DelegationConstraints
│   ├── spend_limit: DelegationSpendLimit?
│   │   ├── amount: 浮点数
│   │   └── currency: 货币代码
│   └── max_token_limit: 整数?
└── expires_at: 时间戳?          ← 可选过期时间
```

**会话级预算**：与委托约束对应，FP 还在会话层面定义了 `SessionBudget`，包含 `max_spend`（金额上限）和 `max_tokens`（令牌上限），使群组交互的资源消耗可控。

---

## 附录 D：经济系统技术规范

白皮书第 2.3 节提到 FP 提供"计量、收据和结算"的经济原语，第 2.4 节提到争议信号。本附录给出经济系统的完整技术链路：**计量 → 凭证 → 结算 → 争议**。

### D.1 架构概览

```
                  ┌──────────────┐
                  │   Activity   │ (交互完成后)
                  └──────┬───────┘
                         │
                         ▼
               ┌──────────────────┐
               │   MeterRecord    │ 计量：用量归因
               │  (subject_ref,   │
               │   unit, quantity) │
               └──────┬───────────┘
                      │ 1..n
                      ▼
               ┌──────────────────┐
               │     Receipt      │ 凭证：签名执行证明
               │  (integrity_     │
               │   proof)         │
               └──────┬───────────┘
                      │ 1..n (receipt_refs)
                      ▼
               ┌──────────────────┐
               │   Settlement     │ 结算：生命周期管理
               │  PENDING →       │
               │  CONFIRMED /     │
               │  REJECTED /      │
               │  DISPUTED        │
               └──────┬───────────┘
                      │ (如有争议)
                      ▼
               ┌──────────────────┐
               │     Dispute      │ 争议：结构化工作流
               │  (reason_code,   │
               │   evidence_refs) │
               └──────────────────┘
```

### D.2 计量记录（MeterRecord）

MeterRecord 是经济链路的起点，记录每个交互的用量归因：

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `meter_id` | 标识符 | ✓ | 自动生成，格式 `meter-{uuid}` |
| `subject_ref` | 标识符 | ✓ | 计量主体（通常为 `activity_id`） |
| `unit` | 字符串 | ✓ | 计量单位：`token`、`ms`、`byte`、`call`、`custom` |
| `quantity` | 浮点数 | ✓ | 用量值，必须 ≥ 0 |
| `metering_policy_ref` | 标识符 | ✓ | 计量策略引用 |
| `metered_at` | 时间戳 | 默认 | UTC 时间 |
| `metadata` | 字典 | 默认 | 扩展元数据 |

**设计考量**：`unit` 字段支持 5 种标准单位（`token`、`ms`、`byte`、`call`、`custom`），覆盖了 LLM 调用（token）、计算耗时（ms）、数据传输（byte）和 API 调用（call）等常见计量场景。`custom` 允许用户定义领域特定的度量单位。

### D.3 收据（Receipt）与签名机制

Receipt 是经济链路的核心凭证——一个**签名的执行证明**，记录"谁为谁做了什么，产生了多少用量"。

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `receipt_id` | 标识符 | ✓ | 自动生成，格式 `rcpt-{uuid}` |
| `activity_id` | 标识符 | ✓ | 关联的活动 |
| `provider_entity_id` | 标识符 | ✓ | 服务提供方实体 |
| `meter_records` | 列表 | ✓ | 关联的计量记录，不可为空 |
| `integrity_proof` | 字符串 | ✓ | 完整性证明（签名） |
| `created_at` | 时间戳 | 默认 | UTC 时间 |

#### D.3.1 签名算法

Receipt 签名支持两种模式，运行时自动选择最强可用算法：

| 模式 | 算法 | 条件 | integrity_proof 格式 |
|------|------|------|---------------------|
| `ed25519` | Ed25519 非对称签名 | `cryptography` 库可用 | `ed25519:{key_ref}:{base64url_sig}` |
| `hmac` | HMAC-SHA256 对称签名 | 回退方案 | `hmac-sha256:{hex_sig}` |

#### D.3.2 规范载荷构造

签名前，Receipt 的载荷经过**确定性 JSON 序列化**（`sort_keys=True`，`separators=(",",":")`），确保跨实现一致性：

```json
{"activity_id":"...","meter_records":[...],"provider_entity_id":"...","receipt_id":"..."}
```

#### D.3.3 签名与验证流程

**签发流程**：
1. 构造规范载荷（canonical payload）
2. 根据配置选择 Ed25519 或 HMAC-SHA256
3. 对载荷签名，生成 `integrity_proof`
4. 组装 Receipt 对象

**验证流程**：
1. 解析 `integrity_proof` 前缀，确定算法
2. Ed25519 模式：从 `key_ref` 查找公钥，验证签名
3. HMAC 模式：用共享密钥重新计算签名并比对
4. 返回布尔结果

**Ed25519 模式的密钥管理**：
- 若初始化时未提供密钥对，自动生成 Ed25519 密钥对
- 公钥通过 `key_ref` 索引，支持多密钥管理
- 验证方只需拥有公钥即可验证，适合多方场景

### D.4 结算（Settlement）

Settlement 管理收据到最终支付的生命周期，是经济链路中从"已证明"到"已结算"的桥梁：

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `settlement_id` | 标识符 | ✓ | 自动生成，格式 `stl-{uuid}` |
| `receipt_refs` | 列表 | ✓ | 关联的 Receipt ID 列表，不可为空 |
| `settlement_ref` | 字符串 | ✓ | 外部结算引用（如 `payment://network/txn-001`） |
| `status` | 枚举 | 默认 | `PENDING` → `CONFIRMED` / `REJECTED` / `DISPUTED` |
| `amount` | 浮点数 | 可选 | 结算金额，若有则必须 ≥ 0 |
| `currency` | 字符串 | 可选 | 货币代码（如 `USD`、`CNY`） |
| `created_at` | 时间戳 | 默认 | UTC 时间 |

#### D.4.1 结算状态机

```
           ┌─────────────┐
           │   PENDING    │ (创建时默认)
           └──────┬───────┘
                  │
         ┌────────┼────────┐
         ▼        ▼        ▼
   ┌───────────┐ ┌─────────┐ ┌──────────┐
   │ CONFIRMED │ │REJECTED │ │ DISPUTED │
   │  (成功)   │ │ (拒绝)  │ │ (争议中) │
   └───────────┘ └─────────┘ └──────────┘
```

**策略门禁**：结算创建时必须通过 `PRE_SETTLE` 策略检查。这意味着策略引擎可以在资金流转前拦截不合规的结算请求，例如超出预算、未经授权的结算方等。

**账本无关性**：`settlement_ref` 字段是一个自由格式的外部引用（如 `payment://stripe/charge-xxx`），FP 不绑定任何特定的支付轨道。这使得 FP 的经济原语可以与任意支付系统（传统银行、加密货币、UCP 等）组合。

### D.5 争议（Dispute）

Dispute 提供结构化的争议解决工作流，使经济链路中的分歧可追踪、可审计：

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `dispute_id` | 标识符 | ✓ | 自动生成，格式 `dsp-{uuid}` |
| `target_ref` | 标识符 | ✓ | 争议目标（通常为 `settlement_id`） |
| `reason_code` | 字符串 | ✓ | 标准化原因代码 |
| `claimant_entity_id` | 标识符 | ✓ | 提出争议的实体 |
| `evidence_refs` | 列表 | 默认 | 证据引用列表 |
| `status` | 字符串 | 默认 | `open` → `closed` |
| `created_at` | 时间戳 | 默认 | UTC 时间 |

**设计要点**：
- `reason_code` 使用标准化代码（而非自由文本），便于自动化处理和统计分析
- `evidence_refs` 可引用事件 ID、收据 ID 或外部证据 URL，形成可追溯的证据链
- 争议的创建和关闭都会被记录为 FPEvent，纳入事件溯源体系

### D.6 端到端流程示例

以下展示一个完整的经济链路执行过程：

```
1. Activity 完成 → 产生执行结果

2. 计量阶段
   meter = meter_record(
       subject_ref = activity_id,
       unit = "call", quantity = 1,
       metering_policy_ref = "policy:metering"
   )

3. 凭证阶段
   receipt = receipts_issue(
       activity_id, provider_entity_id = "fp:agent:seller",
       meter_records = [meter]
   )
   → 对载荷做 Ed25519 签名
   → 发出 "receipt.issued" 事件

4. 结算阶段
   settlement = settlements_create(
       receipt_refs = [receipt.receipt_id],
       settlement_ref = "payment://network/txn-001",
       amount = 49.99, currency = "USD"
   )
   → 触发 PRE_SETTLE 策略检查
   → 记录 ProvenanceRecord

5. 确认
   confirmed = settlements_confirm(settlement_id)
   → status: PENDING → CONFIRMED

6. (可选) 争议
   dispute = disputes_open(
       target_ref = settlement_id,
       reason_code = "overcharge",
       claimant_entity_id = "fp:agent:buyer"
   )
```

### D.7 消息族锚点

白皮书第 2.3 节提到了一组消息族锚点，以下是与经济系统相关的完整定义：

| 锚点 | 语义 | 经济系统关联 |
|------|------|-------------|
| `FP.RECEIPT` | 证明 | Receipt 签发 |
| `FP.SETTLE` | 结算 | Settlement 生命周期 |
| `FP.DISPUTE` | 争议 | Dispute 工作流 |
| `FP.MSG` | 告知 | 通用消息 |
| `FP.SHARE` | 共享 | 数据共享 |
| `FP.INVOKE` | 调用 | 活动调用 |
| `FP.EVENT` | 观察 | 事件通知 |
| `FP.NEGOTIATE` | 协商 | 条款协商 |

---

## 附录 E：治理系统技术规范

白皮书第 2.4 节将监管与监督平面描述为"策略评估和执行、审计和溯源记录"的统一位置。本附录详细说明策略引擎、策略决策和溯源记录的技术实现。

### E.1 架构概览

```
┌──────────────────────────────────────────────────────────────┐
│                     业务操作触发点                             │
│  activities_start → PRE_INVOKE                               │
│  add/remove_membership, grant/revoke_roles → PRE_ROLE_CHANGE │
│  settlements_create → PRE_SETTLE                             │
└────────────────────────┬─────────────────────────────────────┘
                         │
                         ▼
┌──────────────────────────────────────────────────────────────┐
│              GovernanceModule.enforce()                       │
│                                                              │
│  1. 构造 PolicyContext (hook, actor, session, activity, ...) │
│  2. 调用 PolicyEngine.evaluate(context)                      │
│  3. 生成 ProvenanceRecord (无论 allow/deny 都记录)           │
│  4. denied → 抛出 FPError(POLICY_DENIED)                     │
└────────────────────────┬─────────────────────────────────────┘
                         │
                         ▼
┌──────────────────────────────────────────────────────────────┐
│                  ProvenanceStore                              │
│  持久化每一条策略决策，形成完整的审计轨迹                     │
└──────────────────────────────────────────────────────────────┘
```

### E.2 策略钩子（PolicyHook）

FP 定义了 4 种策略钩子，分布在操作生命周期的关键节点：

| 钩子 | 时机 | 触发场景 |
|------|------|----------|
| `PRE_INVOKE` | 活动执行前 | 任何活动的 `start` 调用 |
| `PRE_ROLE_CHANGE` | 角色变更前 | 添加/移除成员、授予/撤销角色 |
| `PRE_SETTLE` | 结算创建前 | 任何 `settlements_create` 调用 |
| `POST_EVENT_AUDIT` | 事件发出后 | 关键事件的事后审计（预留扩展点） |

**设计要点**：钩子名称以 `PRE_` 前缀表示"门禁"语义——操作在通过策略检查之前不会执行。这实现了白皮书所说的"关键决策可以在边界强制执行"。

### E.3 策略上下文（PolicyContext）

每次策略评估时，系统构造一个结构化的上下文对象：

| 字段 | 类型 | 说明 |
|------|------|------|
| `hook` | PolicyHook | 当前钩子类型 |
| `actor_entity_id` | 标识符? | 操作发起者 |
| `session_id` | 标识符? | 关联的会话 |
| `activity_id` | 标识符? | 关联的活动 |
| `operation` | 字符串? | 操作名称（如 `funds.transfer`） |
| `payload` | 字典 | 操作载荷（策略引擎可检查具体参数） |

### E.4 策略引擎（PolicyEngine）协议

策略引擎是一个可插拔的协议接口（Protocol），部署方可实现自定义逻辑：

```
PolicyEngine (Protocol)
└── evaluate(context: PolicyContext) → PolicyDecision

PolicyDecision
├── allowed: 布尔值
├── reason: 字符串      ← 人类可读的决策理由
├── policy_ref: 标识符?  ← 依据的策略引用
├── details: 字典       ← 扩展详情
└── decision_id: 标识符  ← 自动生成，全局唯一
```

FP 提供一个默认实现 `AllowAllPolicyEngine`（全部放行），适用于开发和测试。生产环境预期替换为自定义策略引擎。

**自定义策略示例**：

```python
class ApprovalPolicyEngine(PolicyEngine):
    def evaluate(self, context):
        if (context.hook is PolicyHook.PRE_INVOKE
            and context.operation == "funds.transfer"):
            if context.payload.get("approved_by") != "fp:human:reviewer":
                return deny(
                    "high-risk transfer requires reviewer approval",
                    policy_ref="policy:transfer-approval"
                )
        return allow(policy_ref="policy:default")
```

### E.5 溯源记录（ProvenanceRecord）

每一次策略决策——无论允许还是拒绝——都会生成一条不可变的溯源记录：

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `record_id` | 标识符 | ✓ | 自动生成，格式 `prov-{uuid}` |
| `subject_refs` | 列表 | ✓ | 决策涉及的对象（session_id, activity_id, actor_entity_id 等） |
| `policy_refs` | 列表 | ✓ | 依据的策略引用 |
| `outcome` | 字符串 | ✓ | 决策结果：`allowed`、`denied`、`updated` |
| `signer_ref` | 标识符 | ✓ | 决策签名者（如 `fp:system:policy-engine`） |
| `timestamp` | 时间戳 | 默认 | UTC 时间 |
| `input_digest_refs` | 列表 | 默认 | 输入摘要引用 |
| `metadata` | 字典 | 默认 | 扩展信息，包含 `decision_id`、`reason`、`hook` |

**审计追踪的完整性**：`metadata` 中嵌入了 `decision_id`（与 `PolicyDecision` 关联）、`reason`（决策理由）和 `hook`（触发点），使得审计员可以完整还原"在什么时间点、因为什么策略、对什么操作做出了什么决定"。

### E.6 审计包导出

FP 支持将一个会话的所有证据打包导出，包含：

```json
{
  "session_id": "会话标识",
  "exported_at": "导出时间",
  "events": ["所有 FPEvent"],
  "provenance": ["所有 ProvenanceRecord"],
  "receipts": ["所有 Receipt"],
  "settlements": ["所有 Settlement"]
}
```

这使得审计可以离线进行——审计员可以在不重新运行交互的情况下，在不同策略下检查相同的交互跟踪。

---

## 附录 F：联邦发现技术规范

白皮书第 2.2 节和第 2.5 节提到了传输、发现钩子和配置文件，但未详细描述 FP 的联邦发现机制。本附录完整描述 **Server Card（签名身份卡）→ Directory Service（目录服务）→ Network Resolver（网络路由器）** 三层联邦架构。

### F.1 架构概览

```
┌─────────────────────────────────────────────────────────────────┐
│                    FP 联邦发现三层架构                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Layer 1: Server Card — 联邦身份证                              │
│  每个 FP 服务发布一张签名身份卡，声明"我是谁、我在哪、我能做什么"│
│                                                                 │
│  Layer 2: Directory Service — 联邦电话簿                        │
│  汇聚多张 Server Card，提供注册、查找、健康检查和 TTL 管理       │
│                                                                 │
│  Layer 3: Network Resolver — 联邦路由器                         │
│  将 entity_id 解析为 Server Card，再建立 RPC 连接               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### F.2 Server Card（FPServerCard）

Server Card 是 FP 联邦的身份证——每个 FP 服务实例发布一张，包含足够的信息让其他服务发现和验证它。

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `card_id` | 标识符 | ✓ | 卡唯一 ID，格式 `card-{uuid}` |
| `entity_id` | 标识符 | ✓ | 拥有者实体 ID |
| `fp_version` | 字符串 | ✓ | FP 协议版本 |
| `rpc_url` | URL | ✓ | JSON-RPC 端点地址 |
| `well_known_url` | URL | ✓ | 卡发布地址（`/.well-known/fp-server.json`） |
| `capabilities` | 字典 | 默认 | 能力声明 |
| `metadata` | 字典 | 默认 | 扩展元数据（含 ACL 配置） |
| `sign_alg` | 字符串? | 条件 | 签名算法（`ed25519` 或 `none`） |
| `key_ref` | 字符串? | 条件 | 公钥引用 |
| `signature` | 字符串? | 条件 | Base64url 编码的签名 |
| `issued_at` | RFC3339 | 条件 | 签发时间 |
| `expires_at` | RFC3339 | 条件 | 过期时间 |
| `ttl_seconds` | 整数? | 条件 | 有效期（秒），默认 600 |

**一致性约束**：`sign_alg`、`key_ref`、`signature` 三者必须同时存在或同时缺省。`expires_at` 必须晚于 `issued_at`。`ttl_seconds` 必须大于 0。

#### F.2.1 卡签名流程

```
1. 构造 unsigned 卡
   → sign_alg = "ed25519"
   → key_ref = 公钥引用
   → signature = "pending" (占位)

2. 规范化序列化
   → 移除 signature 字段
   → JSON: sort_keys=True, separators=(",",":")
   → 编码为 UTF-8 bytes

3. Ed25519 签名
   → 用 PEM 私钥对规范载荷签名
   → Base64url 编码（无尾随 =）

4. 组装 signed 卡
   → 将签名写入 signature 字段
   → 返回完整的 FPServerCard
```

**验证流程**：
1. 检查 `sign_alg`：`none` → 接受无签名卡；`ed25519` → 继续
2. 从 `key_ref` 查找公钥
3. 对规范载荷做 Ed25519 验签
4. 返回布尔结果

**过期检查**：
- 若 `expires_at` 存在且 ≤ 当前时间 → 抛出错误
- 若 `expires_at` 不存在 → 视为永不过期

**设计考量**：签名保证卡片不可伪造；TTL 保证过期卡自动失效；确定性 JSON 序列化保证跨实现一致性。

### F.3 目录服务（DirectoryService）

DirectoryService 是联邦电话簿——汇聚多个 FP 服务的 Server Card，提供注册、发现、健康管理和生命周期维护。

#### F.3.1 目录条目

```
DirectoryEntry
├── card: FPServerCard  ← 服务卡
├── healthy: 布尔值     ← 默认 true
├── health_reason: 字符串? ← 不健康原因
└── last_heartbeat_at: 时间戳? ← 最近心跳
```

#### F.3.2 核心操作

| 操作 | 说明 | 安全检查 |
|------|------|----------|
| `publish(card, actor_ref?)` | 注册/更新 Server Card | ACL + 签名验证 + 过期检查 |
| `resolve(entity_id, actor_ref?)` | 按 entity_id 查找卡 | ACL + 过期检查（过期自动删除） |
| `list(actor_ref?)` | 列出所有有效卡 | 逐条 ACL 过滤 |
| `heartbeat(entity_id, replacement_card?)` | 刷新 TTL 或替换卡 | 签名卡必须提供 replacement_card |
| `set_health(entity_id, healthy, reason?)` | 设置健康状态 | — |
| `health(entity_id)` | 查询健康状态 | — |

#### F.3.3 访问控制

目录服务支持基于卡 `metadata` 的 ACL：

- `metadata.acl_publish`：允许发布的 actor 集合
- `metadata.acl_read`：允许读取的 actor 集合

如果未设置 ACL，默认开放。

#### F.3.4 心跳与 TTL 管理

- **未签名卡**：`heartbeat` 直接按 `ttl_seconds` 刷新 `issued_at` 和 `expires_at`
- **已签名卡**：必须提供 `replacement_card`（因为更新时间后签名失效，需要重新签名）
- **过期处理**：`resolve` 时发现过期卡会自动从目录中删除

#### F.3.5 目录 API 规范

FP 定义了一套目录 JSON-RPC 方法：

| 方法 | 说明 |
|------|------|
| `fp/directory.publish` | 发布或更新已签名卡 |
| `fp/directory.resolve` | 按 entity_id 解析卡 |
| `fp/directory.list` | 列出可发现卡 |
| `fp/directory.heartbeat` | 刷新卡 TTL |
| `fp/directory.health` | 查询/更新健康状态 |

### F.4 网络解析器（NetworkResolver）

NetworkResolver 是面向应用层的路由器——将 `entity_id` 解析为可用的 RPC 连接：

```
entity_id → NetworkResolver.discover() → FPServerCard
         → NetworkResolver.connect()  → RemoteFPClient
```

**RemoteFPClient** 封装了对远程 FP 服务的 JSON-RPC 调用，内置了重试策略和熔断器（详见附录 I）。

### F.5 服务发布流程

FP 服务通过 HTTP 发布自身的 Server Card：

1. 服务启动时，自动生成 `FPServerCard`（含 `rpc_url` 和 `well_known_url`）
2. 在 `GET /.well-known/fp-server.json` 端点返回卡的 JSON 序列化
3. 客户端通过 `fetch_server_card(well_known_url)` 拉取卡
4. 拉取后发布到 `DirectoryService` 或 `InMemoryDirectory`

### F.6 联邦发现端到端示例

```
Server A (seller)                    Server B (buyer)
     │                                    │
     │  1. start HTTP, expose card        │
     │     GET /.well-known/fp-server.json│
     │                                    │
     │                              2. fetch_server_card(url_A)
     │                              3. directory.publish(card_A)
     │                                    │
     │                              4. resolver = NetworkResolver(directory)
     │                              5. client = resolver.connect("fp:agent:seller")
     │                              6. client.call("fp/ping")
     │ ◄──────── JSON-RPC ──────────────│
     │  7. 响应                           │
     │ ────────────────────────────────► │
```

---

## 附录 G：安全体系技术规范

白皮书将安全描述为"协议原语"，但未详细说明具体的认证、授权和密码学机制。本附录完整描述 FP 的安全栈。

### G.1 安全栈概览

```
┌─────────────────────────────────────────────────────────────────┐
│                        应用层安全                               │
│  PolicyEngine (策略门禁) + ProvenanceRecord (审计追踪)         │
├─────────────────────────────────────────────────────────────────┤
│                        认证层                                   │
│  JWTAuthenticator (HS256) │ StaticTokenAuthenticator           │
│  → 解析 Bearer Token → 生成 Principal                          │
├─────────────────────────────────────────────────────────────────┤
│                        授权层                                   │
│  ACLAuthorizer: (action, resource) → {principal_id}            │
├─────────────────────────────────────────────────────────────────┤
│                        密码学层                                 │
│  Ed25519 签名 │ HMAC-SHA256 │ SHA256 摘要                      │
├─────────────────────────────────────────────────────────────────┤
│                        传输层安全                               │
│  mTLS (双向 TLS) │ TLS 1.2+                                   │
└─────────────────────────────────────────────────────────────────┘
```

### G.2 认证机制

#### G.2.1 Principal 模型

认证后的身份表示为 `Principal`：

| 字段 | 类型 | 说明 |
|------|------|------|
| `principal_id` | 标识符 | 主体 ID |
| `subject_type` | 字符串 | 主体类型（默认 `entity`） |

#### G.2.2 JWT HS256 认证

FP 内建了 HS256 JWT 认证器，适合服务间（service-to-service）调用：

**编码**：
- Header: `{"alg":"HS256","typ":"JWT"}`
- 确定性序列化 (`sort_keys=True`)
- HMAC-SHA256 签名

**解码与验证**：
1. 拆分三段
2. 验证 HMAC-SHA256 签名
3. 验证 claims：`exp`（过期）、`nbf`（生效前）、`iat`（签发时间）、`iss`（签发者）、`aud`（受众）
4. 支持 `leeway_seconds` 时钟偏差容忍

**JWTAuthenticator 配置**：

| 参数 | 说明 |
|------|------|
| `secret` | HS256 共享密钥 |
| `issuer` | 预期签发者（可选校验） |
| `audience` | 预期受众（可选校验，支持多值） |
| `leeway_seconds` | 时钟偏差容忍（秒） |

#### G.2.3 静态令牌认证

`StaticTokenAuthenticator` 提供简单的令牌→主体映射，适合开发和受控环境。

#### G.2.4 Bearer Token 提取

通用的 `extract_bearer_token(authorization_header)` 从 `Authorization: Bearer <token>` 头中提取令牌。

### G.3 授权机制（ACL）

`ACLAuthorizer` 实现基于访问控制列表的授权：

```
acl: {(action, resource)} → {principal_id 集合}
```

`authorize(principal, action, resource)` → 检查 principal 是否在允许集合中。

### G.4 密码学原语

#### G.4.1 Ed25519 非对称签名

| 操作 | 说明 |
|------|------|
| `generate_ed25519_keypair_pem()` | 生成 PEM 格式密钥对 |
| `sign_ed25519(payload, private_key_pem)` | 签名，返回 Base64url |
| `verify_ed25519(payload, signature, public_key_pem)` | 验签，返回布尔值 |

**使用场景**：Server Card 签名、Receipt 签名。

#### G.4.2 HMAC-SHA256 对称签名

| 操作 | 说明 |
|------|------|
| `sign_hmac_sha256(payload, secret)` | 签名，返回 hex 字符串 |
| `verify_hmac_sha256(payload, secret, signature)` | 验签（常数时间比较） |

**使用场景**：JWT 签名、Receipt 回退签名。

#### G.4.3 SHA256 摘要

`sha256_hex(payload)` → 十六进制摘要，用于指纹计算和完整性校验。

### G.5 mTLS（双向 TLS）

FP 提供内建的 mTLS 配置生成器，适合安全要求较高的部署：

**服务端配置**：
- `PROTOCOL_TLS_SERVER`
- 最低版本 `TLSv1.2`
- 加载服务端证书链
- 加载 CA 证书
- 客户端证书：`CERT_REQUIRED`（强制）或 `CERT_OPTIONAL`（可选）

**客户端配置**：
- 加载 CA 证书用于验证服务端
- 可选加载客户端证书（用于 mTLS）

**MTLSConfig 数据结构**：

| 字段 | 说明 |
|------|------|
| `certfile` | 证书文件路径 |
| `keyfile` | 私钥文件路径 |
| `ca_certfile` | CA 证书文件路径 |
| `require_client_cert` | 是否强制要求客户端证书 |

---

## 附录 H：可观测性技术规范

白皮书多处提到"事件化交互"和"端到端证据脊柱"，本附录详细说明事件溯源、游标重放、ACK 确认和背压控制的技术实现。

### H.1 事件模型（FPEvent）

FPEvent 是 FP 可观测性的原子单元：

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `event_id` | 标识符 | ✓ | 全局唯一事件 ID |
| `event_type` | 字符串 | ✓ | 事件类型（如 `activity.started`、`receipt.issued`） |
| `session_id` | 标识符 | ✓ | 关联的会话 |
| `producer_entity_id` | 标识符 | ✓ | 事件生产者 |
| `occurred_at` | 时间戳 | 默认 | 事件发生时间 |
| `activity_id` | 标识符? | 可选 | 关联的活动 |
| `trace_id` | 标识符? | 可选 | 分布式追踪 ID |
| `causation_id` | 标识符? | 可选 | 因果关联 ID |
| `payload` | 字典 | 默认 | 事件载荷 |
| `policy_ref` | 标识符? | 可选 | 关联的策略引用 |
| `evidence_refs` | 列表 | 默认 | 证据引用列表 |

**关联字段设计**：`trace_id` 支持跨服务的分布式追踪，`causation_id` 记录事件的因果链条——当事件 B 因事件 A 而产生时，B 的 `causation_id` 指向 A 的 `event_id`。

### H.2 Envelope（可追踪载荷）

Envelope 是 FP 消息的标准化载体，将追踪元数据与业务载荷绑定在一起：

| 字段 | 类型 | 说明 |
|------|------|------|
| `fp_version` | 字符串 | 协议版本 |
| `message_id` | 标识符 | 消息唯一 ID |
| `family` | MessageFamily | 消息族（MSG/SHARE/INVOKE/EVENT/RECEIPT/SETTLE/NEGOTIATE/DISPUTE） |
| `trace_id` | 标识符 | 追踪 ID |
| `from_entity` | 标识符 | 发送方实体 |
| `to_entity` | 标识符 | 接收方实体 |
| `payload` | 字典 | 业务载荷 |
| `sent_at` | 时间戳 | 发送时间 |
| `span_id` | 标识符? | 追踪 span |
| `causation_id` | 标识符? | 因果链 |
| `session_id` | 标识符? | 会话 ID |
| `activity_id` | 标识符? | 活动 ID |
| `ttl_ms` | 整数? | 消息生存期（毫秒） |
| `extensions` | 列表 | 扩展标识列表 |
| `policy_ref` | 标识符? | 策略引用 |

FP 提供 `derive_child_envelope(parent, family, payload)` 辅助函数，从父 Envelope 派生子 Envelope，自动继承 `trace_id` 并设置 `causation_id`，保持因果链完整。

### H.3 事件引擎（EventEngine）

EventEngine 是事件溯源的核心运行时，管理事件的发布、流、读取、重放和确认。

#### H.3.1 流状态

```
_StreamState
├── stream_id: 标识符     ← 流的唯一 ID
├── session_id: 标识符    ← 关联的会话
├── activity_id: 标识符?  ← 可选关联的活动
├── cursor_event_id: 标识符? ← 当前读取游标
└── acked_event_ids: {集合}  ← 已确认的事件 ID
```

#### H.3.2 核心操作

| 操作 | 说明 |
|------|------|
| `publish(event)` | 写入会话流（`session_id:*`）和活动流（`session_id:activity_id`） |
| `stream(session_id, activity_id?)` | 创建 `EventStreamHandle`，初始化游标 |
| `read(stream_id, limit)` | 从游标之后按序读取事件，更新游标 |
| `resubscribe(stream_id, last_event_id)` | 将游标移动到指定事件之后（断线重连） |
| `ack(stream_id, event_ids)` | 确认已消费的事件，通知背压控制器 |

#### H.3.3 游标重放

游标重放是事件溯源的核心能力，支持从任意时间点回放：

```
1. 首次订阅
   stream_handle = engine.stream(session_id)
   events = engine.read(stream_handle.stream_id, limit=100)
   → 从流的开头读取

2. 断线后重连
   engine.resubscribe(stream_id, last_acked_event_id)
   events = engine.read(stream_id, limit=100)
   → 从上次确认的事件之后继续读取

3. 全量重放
   events = store.replay_from(stream_key, None, limit=10000)
   → 从头读取所有事件
```

### H.4 ACK 语义

FP 的事件确认采用显式 ACK 模式：

1. 消费者通过 `fp/events.read` 读取事件
2. 处理完成后，通过 `fp/events.ack` 确认事件 ID
3. 背压控制器跟踪未 ACK 事件数量
4. 超过窗口大小时，`read` 返回 `FP_BACKPRESSURE` 错误
5. 断线重连时，`resubscribe(stream_id, last_acked_id)` 从上次 ACK 位置继续

### H.5 背压控制（Backpressure）

BackpressureController 防止消费者被事件洪流淹没：

- `window_size`：允许的最大未确认事件数
- `on_deliver(stream_id)`：投递时检查窗口，超限则拒绝
- `on_ack(stream_id, count)`：确认后释放窗口

### H.6 事件存储

FP 提供两种 EventStore 实现：

| 实现 | 适用场景 |
|------|----------|
| `InMemoryEventStore` | 开发、测试 |
| `SQLiteEventStore` | 生产（带持久化） |

两者均支持 `append(stream_key, events)` 和 `replay_from(stream_key, last_event_id, limit)` 接口。

---

## 附录 I：可靠性机制技术规范

白皮书未专门讨论可靠性，但 FP 的参考实现内建了幂等性保护、熔断器和重试策略，为生产环境提供运行时韧性。

### I.1 幂等性保护（IdempotencyGuard）

IdempotencyGuard 防止相同操作被重复执行，同时检测意外的请求冲突：

**工作流程**：
1. 请求携带 `idempotency_key` 和 `fingerprint`（操作参数的确定性哈希）
2. `check(key, fingerprint)`：
   - 无匹配 key → 返回 `None`（首次请求，允许执行）
   - 有匹配 key 且 fingerprint 相同 → 返回缓存结果（幂等重放）
   - 有匹配 key 但 fingerprint 不同 → 抛出 `FP_CONFLICT`（参数冲突）
3. 操作成功后，`store(key, result, fingerprint)` 缓存结果

**指纹计算**：指纹由 `{session_id, owner_entity_id, initiator_entity_id, operation, input_payload}` 的确定性 JSON 序列化生成，确保相同参数产生相同指纹。

### I.2 活动状态机（Activity State Machine）

Activity 拥有完整的状态机，管理执行生命周期：

```
                    ┌─────────────┐
                    │  SUBMITTED  │ (初始状态)
                    └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
        ┌───────────┐ ┌──────────┐ ┌──────────┐
        │  WORKING  │ │ CANCELED │ │ REJECTED │
        └─────┬─────┘ └──────────┘ └──────────┘
              │
    ┌─────────┼─────────┬──────────┬──────────┐
    ▼         ▼         ▼          ▼          ▼
┌────────┐ ┌────────┐ ┌─────────┐ ┌────────┐ ┌────────┐
│  INPUT │ │  AUTH  │ │COMPLETED│ │ FAILED │ │CANCELED│
│REQUIRED│ │REQUIRED│ │         │ │        │ │        │
└────┬───┘ └───┬────┘ └─────────┘ └────────┘ └────────┘
     │         │
     ▼         ▼
  WORKING   WORKING
  或 CANCELED  或 CANCELED 或 REJECTED
```

**8 种状态**：

| 状态 | 说明 | 可转换到 |
|------|------|----------|
| `SUBMITTED` | 已提交，等待执行 | WORKING, CANCELED, REJECTED |
| `WORKING` | 执行中 | INPUT_REQUIRED, AUTH_REQUIRED, COMPLETED, FAILED, CANCELED, REJECTED |
| `INPUT_REQUIRED` | 需要用户输入 | WORKING, CANCELED |
| `AUTH_REQUIRED` | 需要授权 | WORKING, CANCELED, REJECTED |
| `COMPLETED` | 成功完成 | （终态） |
| `FAILED` | 执行失败 | （终态） |
| `CANCELED` | 已取消 | （终态） |
| `REJECTED` | 被拒绝 | （终态） |

状态转换受到严格约束：任何非法转换都会抛出错误。`COMPLETED`、`FAILED`、`CANCELED`、`REJECTED` 是终态，不可再转换。

### I.3 熔断器（CircuitBreaker）

熔断器防止对持续失败的远程服务的无效请求：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `failure_threshold` | — | 触发熔断的连续失败次数 |
| `recovery_timeout_seconds` | — | 熔断后的恢复等待时间 |

**状态机**：
```
CLOSED (正常) ──[连续失败达阈值]──► OPEN (熔断)
                                       │
                              [等待 recovery_timeout]
                                       │
                                       ▼
                                  HALF-OPEN (试探)
                              ┌─[成功]─► CLOSED
                              └─[失败]─► OPEN
```

当熔断器处于 `OPEN` 状态且未到恢复超时时，`before_call()` 直接抛出 `FP_RATE_LIMITED` 错误，避免向不健康的服务发送请求。

### I.4 重试策略（RetryPolicy）

重试策略为瞬时故障提供自动恢复：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `max_attempts` | 1 | 最大尝试次数（1 = 不重试） |
| `backoff_initial_seconds` | 0.05 | 初始退避时间 |
| `backoff_max_seconds` | 1.0 | 最大退避时间 |
| `backoff_multiplier` | 2.0 | 退避乘数 |
| `jitter_ratio` | 0.2 | 随机抖动比例 |
| `retryable_http_status` | {429, 500, 502, 503, 504} | 可重试的 HTTP 状态码 |

**退避算法**：指数退避 + 随机抖动
```
delay = min(initial × multiplier^attempt, max)
jittered_delay = delay × (1 + random(-jitter_ratio, +jitter_ratio))
```

### I.5 可靠性组合

在 FP 的 HTTP 客户端传输中，三种可靠性机制协同工作：

```
请求发起
  │
  ├─ 1. CircuitBreaker.before_call()  ← 熔断检查
  │     → OPEN 状态直接拒绝
  │
  ├─ 2. 发送请求
  │
  ├─ 3a. 成功 → CircuitBreaker.record_success()
  │
  └─ 3b. 失败 → CircuitBreaker.record_failure()
        │
        └─ RetryPolicy.delay_for_attempt() → 退避 → 重试
           (在 max_attempts 内循环)
```

幂等性保护确保即使重试导致请求重复，服务端也能正确处理。

---

## 附录 J：JSON-RPC API 方法清单

FP 通过 JSON-RPC 2.0 暴露所有能力，以下是完整的方法清单：

### 系统

| 方法 | 说明 |
|------|------|
| `fp/ping` | 健康检查 |

### 实体与组织

| 方法 | 说明 |
|------|------|
| `fp/entities.register` | 注册实体 |
| `fp/entities.get` | 获取实体 |
| `fp/entities.list` | 列出实体 |
| `fp/organizations.create` | 创建组织 |
| `fp/organizations.get` | 获取组织 |
| `fp/organizations.list` | 列出组织 |
| `fp/memberships.add` | 添加成员 |
| `fp/memberships.remove` | 移除成员 |
| `fp/memberships.grantRoles` | 授予角色 |
| `fp/memberships.revokeRoles` | 撤销角色 |
| `fp/memberships.list` | 列出成员 |

### 会话与活动

| 方法 | 说明 |
|------|------|
| `fp/sessions.create` | 创建会话 |
| `fp/sessions.close` | 关闭会话 |
| `fp/sessions.get` | 获取会话 |
| `fp/activities.start` | 启动活动 |
| `fp/activities.transition` | 活动状态转换 |
| `fp/activities.get` | 获取活动 |

### 事件

| 方法 | 说明 |
|------|------|
| `fp/events.publish` | 发布事件 |
| `fp/events.stream` | 创建事件流 |
| `fp/events.read` | 读取事件 |
| `fp/events.resubscribe` | 重新订阅 |
| `fp/events.ack` | 确认事件 |
| `fp/events.replay` | 重放事件 |

### 经济

| 方法 | 说明 |
|------|------|
| `fp/meter.record` | 创建计量记录 |
| `fp/receipts.issue` | 签发收据 |
| `fp/receipts.list` | 列出收据 |
| `fp/receipts.listPage` | 分页列出收据 |
| `fp/settlements.create` | 创建结算 |
| `fp/settlements.confirm` | 确认结算 |
| `fp/settlements.list` | 列出结算 |
| `fp/settlements.listPage` | 分页列出结算 |
| `fp/disputes.open` | 开启争议 |
| `fp/disputes.list` | 列出争议 |
| `fp/disputes.listPage` | 分页列出争议 |

### 溯源

| 方法 | 说明 |
|------|------|
| `fp/provenance.list` | 列出溯源记录 |
| `fp/provenance.listPage` | 分页列出溯源记录 |

### 联邦目录

| 方法 | 说明 |
|------|------|
| `fp/directory.publish` | 发布 Server Card |
| `fp/directory.resolve` | 解析 Server Card |
| `fp/directory.list` | 列出 Server Cards |
| `fp/directory.heartbeat` | 心跳刷新 |
| `fp/directory.health` | 健康状态 |
