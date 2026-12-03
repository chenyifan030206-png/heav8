# HP-PFN 架构与实现范围

M6 解析原型用 96 维 token、4 个注意力头、4 层上下文 Transformer 和 192 维 GELU FFN。查询只对上下文交叉注意力，无位置编码。输出单个高斯的均值与正方差。本机为 i7-14700K，实际用 2 个 CPU 线程、PyTorch 2.9.1+cpu。此网络参数 356,258 个，使用 AdamW、学习率 3e-4、权重衰减 0.01、梯度范数上限 1.0、dropout 0.05、batch 最大 16。每轮取同一 1,000 个独立生成任务，24 轮，未扩展到 10,000 个。普通开发集 KL 最低为第 20 轮。1 轮吞吐试跑约 0.58 秒。

M1、M2、M3、M5 的独立生成或形式原型见 process_prior。网络尚未接入分层 token、物理过程、相关多元概率头或分支混合。M4 和 M7 未实现。未来混合时，各分支应输出完整联合密度，混合方差包含分支内方差和分支间均值差。概率解码应保留条件可见性与不同任务的独立回退。当前代数变换不能替代多元分布校准。

## 开源审计

| 项目 | 核验提交与代码许可 | 可参考模块和自主实现 |
|---|---|---|
| [PFNs](https://github.com/SamuelGabriel/PFNs/tree/f04d3cad1d4d464f1039ec04d55b8f004b60494a) | Apache-2.0，原地址跳转至维护仓库 | 合成 prior 接口、集合式上下文。解析教师、训练脚本本轮自主实现 |
| [PFNs4BO](https://github.com/automl/PFNs4BO/tree/4c0d901e4e0f1d5afd4b12e33974525cf3493dd3) | Apache-2.0 | 后验代理与采集函数的参考。未引入候选搜索 |
| [TabPFN](https://github.com/PriorLabs/TabPFN/tree/45e2cdc783a0f9ba43e9f8b493999c8f3a7ddc33) | Apache-2.0 代码，模型权重另许可 | 作为未来强基准。此轮仅复用已验证 Phase I-E/Phase I-C 指标 |
| [MFTabPFN](https://github.com/Rockou/MFTabPFN/tree/34bee8546c804b727d01a5239b5db48796bbd8ea) | Apache-2.0 | 低保真 PFN 与高保真残差参考。此轮未引入微调或权重 |

从工作树仓库根目录运行。Python 3.12、PyTorch 2.9.1 CPU、NumPy 2.5.5。

```text
python -m unittest phase1f.test_phase1f -v
python -m phase1f.run
python -m phase1f.audit
```

权重 SHA-256 和模型环境在 analytic_gate.json。默认将本轮新训练权重保存至本地 `phase1f/local/gaussian_pfn.pt`。重复训练在硬件不同的情况下可能存在数值或序列化差异。CI 运行单元测试。未引入第三方模型授权或旧冻结结果的写操作。
