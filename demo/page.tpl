<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="description" content="用 2 张命令回执、1 条缺失事件和 270 组可复算输入，理解 DSH 的任务验收。非官方离线交互实验。">
<title>退出码 1，能留下哪份报告？ · DSH Verdict Lab</title>
<style>/*BASE*//*MORE*/</style>
</head>
<body>
<a class="skip" href="#stage">跳到实验</a>
<header class="top">
<div class="brand"><svg aria-hidden="true" width="36" height="36" viewBox="0 0 36 36"><rect width="36" height="36" rx="7" fill="#173e38"/><path d="M8 8h5l5 12L23 8h5L18 30Z" fill="#f8f6ec"/><path d="m8 25 4 0 2 4H8z" fill="#ff6944"/></svg><div>VERDICT LAB<small>DSH  ×  命令验收实验室</small></div></div>
<nav aria-label="主要内容">
<button data-page="case"><span>01</span>同码盲测</button>
<button data-page="chain"><span>02</span>缺失事件</button>
<button data-page="grid"><span>03</span>270 次判定</button>
<button data-page="notes"><span>04</span>实验记录</button>
</nav>
<a class="repo" href="https://github.com/VelVet8418/dsh-verdict-lab" target="_blank" rel="noopener noreferrer">GitHub <span aria-hidden="true">↗</span></a>
</header>
<main id="stage" tabindex="-1">
<section id="case" aria-labelledby="mainTitle" class="page">
  <div class="opening">
    <div class="intro">
      <p class="eyebrow"><b>01</b><span>两条命令</span> <i></i> <span>一次盲测</span></p>
      <h1 id="mainTitle">退出码都是<em> 1</em><br>留下哪份报告<span class="punct">？</span></h1>
      <p class="lede">两轮 DSH 都正常结束，工具也都显示完成。<br class="wide">你能只凭这两张回执决定吗？</p>
      <div class="guess" aria-label="选择你的判断">
        <div class="pair"><button data-answer="left"><span>只留左边</span><kbd>A</kbd></button><button data-answer="right"><span>只留右边</span><kbd>B</kbd></button></div>
        <button id="both" data-answer="hold"><span>证据不足，先看输出</span><kbd>C</kbd></button>
      </div>
      <div class="resolution" hidden>
        <h2 id="response" aria-live="polite"></h2>
        <p>左边有违规报告，第一张票已超过预算。右边没查到编号，不能给判词。</p>
        <div class="act"><button class="primary" data-go="chain">下一步，删掉 final <span aria-hidden="true">→</span></button><button class="link" id="reset">再试一次</button></div>
      </div>
    </div>
    <div class="desk">
      <div class="dial"><span><i></i> HEADLESS &nbsp; / &nbsp; STDOUT</span><span>WIN · RC.4</span></div>
      <div class="receipts" id="receipts"></div>
      <div class="endstrip"><span id="phase">业务输出已遮挡</span><div class="barcode" aria-hidden="true"></div><span>02 / 02</span></div>
    </div>
  </div>
  <div class="info-line"><span class="tag">实测范围</span><span>Windows · 真实 DSH · 本地模拟回复 · 两条 Python 命令实际执行</span><button class="link" data-source="cases">查看证据字段 <b>↗</b></button></div>
</section>

<section id="chain" class="page" hidden aria-labelledby="chainTitle">
  <div class="titlebar"><div><p class="eyebrow"><b>02</b>命令验收 <i></i> 事件完整性</p><h2 id="chainTitle">少一条 final，还能下结论吗？</h2></div><button class="link" data-source="chain">数据来源 ↗</button></div>
  <div class="event-layout">
    <div>
      <p class="lede">切换一处证据，对照独立规则和真实模型当时的回答。</p>
      <div id="presets" class="choice" aria-label="选择证据改动"></div>
      <div class="legendbox">
        <b>另外三条真实边界</b>
        <p>上游模拟服务指定回复，DSH 负责实际运行。</p>
        <div id="boundaries"></div>
      </div>
    </div>
    <div class="event-sheet">
      <div class="sheet-head"><span id="eventName"></span><span id="eventType"></span></div>
      <div id="timeline" aria-live="polite"></div>
      <div class="finalscore" id="chainVerdict"></div>
      <div id="reason"></div>
    </div>
  </div>
  <div class="info-line"><span>同一次模型回答包含 18 项断言。14 条实测节选均匹配，4 条人工改动中漏判 1 条。</span><button class="link" data-go="grid">看 270 组输入 →</button></div>
</section>
<section id="grid" class="page" hidden aria-labelledby="gridTitle">
  <div class="titlebar"><div><p class="eyebrow"><b>03</b>固定题集 <i></i> 事后最多能判对多少</p><h2 id="gridTitle">还原预算与时间，得看什么？</h2></div><button class="link" data-source="grid">怎么算 ↗</button></div>
  <div class="grid-layout">
    <div class="controls">
      <p class="smallcap">调度器能看到什么</p><div id="features" class="choice"></div>
      <div id="scoreboard" aria-live="polite"></div>
      <button id="twin" class="switch">切换一分钱与一分钟 <span aria-hidden="true">⇄</span></button>
    </div>
    <div class="matrixbox">
      <div class="matrix-head"><span>270 份行程 · 每格一份</span><div><span class="ok-dot">猜中</span><span class="bad-dot">猜错</span></div></div>
      <div class="matrix-scroll"><div id="matrix"></div></div>
      <div id="selectedGrid"></div>
      <div class="tip">点格子或用方向键切换行程。每行是预算和首票，每六列依次取 10:30、10:59、11:00、11:01、13:00、时间未知。</div>
    </div>
  </div>
  <div class="info-line"><span>每份输入等权，按可见字段分组，组内统一猜最常见的答案。只解释这组样例。</span><button class="link" data-go="notes">查看实测边界 →</button></div>
</section>
<section id="notes" class="page" hidden aria-labelledby="notesTitle">
  <div class="titlebar"><div><p class="eyebrow"><b>04</b>实测档案 <i></i> 证据与局限</p><h2 id="notesTitle">六份可以核对的实测记录</h2></div><button class="link" data-source="how">复跑入口 ↗</button></div>
  <div class="notebook"><div id="noteTabs" class="choice" aria-label="选择实验"></div><div id="notePaper" aria-live="polite"></div></div>
  <div class="info-line"><span>2026-12-20 · Windows 本机记录。没有第三方复现或官方评审。</span><button class="link" data-go="case">回到第一题 ↺</button></div>
</section>
</main>
<footer><span>非官方社区项目 · AI 辅助开发与实测</span><span>离线交互 · 页面不执行命令或调用模型</span><button class="link" data-source="how">复跑与许可 ↗</button></footer>
<dialog id="drawer" aria-labelledby="dialogTitle"><button id="close" aria-label="关闭说明">×</button><h2 id="dialogTitle"></h2><div id="detail"></div></dialog>
<noscript>此交互实验需要 JavaScript。也可以在下载的仓库根目录运行 python -I -B -X utf8 verify.py 离线复核。</noscript>
<script id="data" type="application/json">/*DATA*/</script>
<script>/*MAIN*//*GRID*//*NOTES*/</script>
</body>
</html>
