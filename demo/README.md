# 在浏览器里验收两条命令

另有[跨平台基准与验收页](../benchmarks/)，可查看 Linux 与 Windows 的逐次计时和配对实验。

[下载单文件 HTML](https://github.com/VelVet8418/dsh-verdict-lab/releases/download/v0.2.0/dsh-verdict-lab.html)，保存后在浏览器打开。已下载源码可以直接打开根目录的 [index.html](../index.html)。无需构建、联网、模型或凭据。点击明确标注的 GitHub 和来源链接才会访问外部网页。

1. **同码盲测。** 按 A、B、C 选择，揭开两张命令回执，再对照 [rc.4 实测](../kit/records/rc4.json)里的 B 和 T1-99。
2. **缺失事件。** 对照 R12 和 R03，两个输入保留同一份命令报告。R03 是故意删除终态证据的负对照。[模型原始判词](../blind/review-first.json)漏掉了这一次改动。沿左侧按钮还可以检查 3 条真实的宿主边界结果。
3. **270 次判定。** 选“再看状态数量”，互换超支一分钱和重叠一分钟。两份行程给出相同的状态数和命令码，必须报告的违反项却不同。点击格子、按方向键或使用下面的四个选项修改输入。网页按[固定输入](../kit/records/grid.json)重新分组，不在浏览器中调用 TripVerify。
4. **实验记录。** 查看插件安装、Skill 发现、Windows 中文输出、日志题、上游基准和社区复核。记录来自 Windows 上的非官方实验。各项局限见对应实验原文。

![相同统计数量下，预算和时间可以是不同的违反项](grid.png)

## 从证据重新生成

在仓库根目录使用 Python 3.12+。第一条只在内存中比对，第二条会重写生成的 HTML。发布副本的证据链接固定到 v0.1.0。

```sh
python -I -B -X utf8 demo/build.py --check
python -I -B -X utf8 demo/build.py
```

[构建器](build.py)嵌入样式、交互脚本和公开摘要，核对盲题提示词摘要。无第三方 JS 或字体。界面部分讲解和预期为手写，静态页面无法证明底层程序确曾运行。重跑底层工具见 [kit](../kit/README.md)。

## 浏览器检查

可选步骤，需要已安装 Playwright Python 1.57.0 及对应的 Chromium、Firefox、WebKit 引擎。在仓库根目录用新文件名运行。

```sh
python -I -B -X utf8 demo/test_ui.py index.html --save new-browser-results.json
```

[实测记录](browsers.json)覆盖 1440 × 900 与 390 × 844 两个视口，每组都测了 3 个选择、8 种事件、6 组字段、6 份记录、4 个弹窗和键盘操作。三种引擎共六组均未观察到页面脚本异常或 HTTP(S) 请求。Windows 上 Playwright 的 WebKit 在离线模式中连本机 file 页面也会拒绝，因此 WebKit 用拦截 HTTP(S) 路由的方式验证。另两个引擎同时启用离线模式。测试没有点击外站链接，窄窗口也不能代表真实手机。
