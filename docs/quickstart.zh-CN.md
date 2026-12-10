# RDE 科研写作与科研工具

只需修改论文时，单独安装写作 Skill。在科研项目目录运行以下命令，然后在该项目开启新的 Codex 聊天。没有 Node.js 时，可把 [Skill 文件夹](../skills/rde-scientific-writing)复制到项目的 `.agents/skills/`。

```sh
npx skills add hengyuhang61-creator/research-decision-engine --skill rde-scientific-writing --agent codex -y
```

可以直接输入「使用 `$rde-scientific-writing`，根据原稿、图表和计算结果修改我的 Results 与 Discussion。保留数值及引用，指出比较实际支持的结论，并给出可编辑稿。」[翼型噪声原稿、改稿及图表](../examples/scientific-writing-airfoil)

需要计算、论文检索、可编辑科研图表或 MCP 时，从 [GitHub v1.3.0 正式版](https://github.com/hengyuhang61-creator/research-decision-engine/releases/tag/v1.3.0) 下载 Python wheel，或按 [安装指南](codex.md) 使用直接安装地址。

当前源码有可单独运行的 [CFD 剖面比较](../tools/cfd-profile-audit)、[数值失败案例](../benchmarks/solverfails)和[预测时间泄漏检查](../benchmarks/point-in-time)。这些案例可以先单独运行，再用于自己的计算。 [反馈安装问题或科研案例](https://github.com/hengyuhang61-creator/research-decision-engine/issues/new?template=research-case.yml)
