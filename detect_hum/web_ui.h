#pragma once

const char WEB_PAGE[] PROGMEM = R"HTML(
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
  <title>画板湿度监控</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #07111f;
      --panel: rgba(18, 33, 52, .88);
      --line: rgba(148, 163, 184, .18);
      --text: #e7eef8;
      --muted: #91a3ba;
      --blue: #38bdf8;
      --green: #34d399;
      --orange: #fb923c;
      --red: #fb7185;
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: var(--text);
      background:
        radial-gradient(circle at 15% 0%, rgba(14, 165, 233, .20), transparent 34rem),
        linear-gradient(160deg, #07111f, #0b1626 55%, #08111d);
    }

    .wrap { width: min(920px, 100%); margin: auto; padding: 24px 16px 40px; }
    header { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 18px; }
    h1 { margin: 0; font-size: clamp(24px, 6vw, 38px); letter-spacing: -.04em; }
    .subtitle { margin: 7px 0 0; color: var(--muted); font-size: 14px; }
    .online { padding: 7px 11px; border: 1px solid var(--line); border-radius: 99px; color: var(--muted); font-size: 12px; white-space: nowrap; }
    .online.ok { color: var(--green); border-color: rgba(52, 211, 153, .4); background: rgba(52, 211, 153, .08); }
    .online.bad { color: var(--red); border-color: rgba(251, 113, 133, .4); background: rgba(251, 113, 133, .08); }

    .panel { background: var(--panel); border: 1px solid var(--line); border-radius: 20px; box-shadow: 0 18px 60px rgba(0, 0, 0, .22); }
    .hero { padding: 20px; display: grid; grid-template-columns: 1.35fr 1fr; gap: 18px; }
    .heater { display: flex; align-items: center; gap: 15px; }
    .dot { width: 54px; height: 54px; border-radius: 50%; background: #334155; box-shadow: 0 0 0 9px rgba(148, 163, 184, .06); transition: .25s; flex: 0 0 auto; }
    .dot.on { background: var(--orange); box-shadow: 0 0 0 9px rgba(251, 146, 60, .12), 0 0 35px rgba(251, 146, 60, .5); }
    .label { color: var(--muted); font-size: 13px; }
    .big { margin-top: 3px; font-size: clamp(25px, 7vw, 40px); font-weight: 750; letter-spacing: -.04em; }
    .meta { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .meta > div { padding: 12px; border-radius: 14px; background: rgba(7, 17, 31, .54); border: 1px solid var(--line); }
    .value { margin-top: 5px; font-size: 18px; font-weight: 650; }

    .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-top: 12px; }
    .sensor { padding: 18px; min-height: 150px; }
    .sensor-head { display: flex; justify-content: space-between; align-items: center; }
    .sensor-name { font-weight: 700; }
    .badge { padding: 4px 8px; border-radius: 99px; font-size: 11px; color: var(--green); background: rgba(52, 211, 153, .1); }
    .badge.invalid { color: var(--red); background: rgba(251, 113, 133, .1); }
    .moisture { margin: 18px 0 6px; font-size: 38px; font-weight: 760; letter-spacing: -.05em; }
    .raw { color: var(--muted); font-size: 13px; }
    .bar { height: 7px; margin-top: 14px; overflow: hidden; border-radius: 10px; background: rgba(148, 163, 184, .12); }
    .bar > i { display: block; height: 100%; width: 0; border-radius: inherit; background: linear-gradient(90deg, var(--blue), #818cf8); transition: width .35s; }

    .footer { margin-top: 12px; padding: 15px 18px; display: flex; justify-content: space-between; gap: 12px; color: var(--muted); font-size: 12px; }
    .fault { color: var(--red); }

    @media (max-width: 680px) {
      .hero { grid-template-columns: 1fr; }
      .grid { grid-template-columns: 1fr; }
      .sensor { min-height: 136px; }
      .footer { flex-direction: column; }
    }
  </style>
</head>
<body>
  <main class="wrap">
    <header>
      <div>
        <h1>画板湿度监控</h1>
        <p class="subtitle">三区域湿度与加热膜实时状态</p>
      </div>
      <div id="online" class="online">连接中…</div>
    </header>

    <section class="panel hero">
      <div class="heater">
        <div id="heaterDot" class="dot"></div>
        <div>
          <div class="label">加热控制输出</div>
          <div id="heaterText" class="big">读取中…</div>
          <div id="stateText" class="subtitle">--</div>
        </div>
      </div>
      <div class="meta">
        <div><div class="label">最湿区域</div><div id="wettest" class="value">--</div></div>
        <div><div class="label">最高湿度</div><div id="maximum" class="value">--</div></div>
        <div><div class="label">自动模式</div><div id="auto" class="value">--</div></div>
        <div><div class="label">冷却剩余</div><div id="cooldown" class="value">--</div></div>
      </div>
    </section>

    <section id="sensors" class="grid"></section>

    <section class="panel footer">
      <span id="rule">开启≥60% · 关闭≤45% · 连续3次</span>
      <span id="detail">只读监控页 · 等待数据…</span>
    </section>
  </main>

  <script>
    const $ = id => document.getElementById(id);
    const states = {
      IDLE: '待机', HEATING: '自动加热', MANUAL_TEST: '手动测试',
      COOLDOWN: '冷却中', FAULT: '故障锁定'
    };

    function sensorCard(sensor, index) {
      const valid = sensor.valid && sensor.moisture !== null;
      const moisture = valid ? sensor.moisture.toFixed(1) : '--';
      const width = valid ? Math.max(0, Math.min(100, sensor.moisture)) : 0;
      return `<article class="panel sensor">
        <div class="sensor-head"><span class="sensor-name">区域 ${index + 1}</span><span class="badge ${valid ? '' : 'invalid'}">${valid ? '正常' : '无效'}</span></div>
        <div class="moisture">${moisture}${valid ? '<small>%</small>' : ''}</div>
        <div class="raw">RAW ${sensor.raw ?? '--'} · ${sensor.voltage === null ? '--' : sensor.voltage.toFixed(2) + ' V'}</div>
        <div class="bar"><i style="width:${width}%"></i></div>
      </article>`;
    }

    function render(data) {
      const stale = data.sampleAgeMs !== null && data.sampleAgeMs > 4000;
      $('online').textContent = stale ? '数据已过期' : `路由器已连接 · ${data.wifiRssi} dBm`;
      $('online').className = stale ? 'online bad' : 'online ok';
      $('heaterText').textContent = data.heaterOn ? '输出已开启' : '输出已关闭';
      $('heaterDot').className = data.heaterOn ? 'dot on' : 'dot';
      $('stateText').textContent = states[data.state] || data.state;
      $('auto').textContent = data.autoEnabled ? '已启用' : '已锁定';
      $('cooldown').textContent = data.cooldownRemainingSec > 0 ? `${data.cooldownRemainingSec} 秒` : '--';
      $('wettest').textContent = data.wettestSensor > 0 ? `区域 ${data.wettestSensor}` : '--';
      $('maximum').textContent = data.maxMoisture === null ? '--' : `${data.maxMoisture.toFixed(1)}%`;
      $('sensors').innerHTML = data.sensors.map(sensorCard).join('');
      $('rule').textContent = `开启≥${data.thresholdOn}% · 关闭≤${data.thresholdOff}% · 连续${data.stableReadings}次`;

      const age = data.sampleAgeMs === null ? '尚无完整采样' : `数据 ${Math.round(data.sampleAgeMs / 100) / 10}秒前更新`;
      const fault = data.state === 'FAULT' ? ` · 故障：${data.fault}` : '';
      $('detail').textContent = `只读监控 · IP ${data.ip || '--'} · ${age} · 运行 ${Math.floor(data.uptimeSec / 60)} 分钟${fault}`;
      $('detail').className = data.state === 'FAULT' || stale ? 'fault' : '';
    }

    async function refresh() {
      try {
        const response = await fetch('/api/status', { cache: 'no-store' });
        if (!response.ok) throw new Error(response.status);
        render(await response.json());
      } catch (error) {
        $('online').textContent = '连接中断';
        $('online').className = 'online bad';
      }
    }

    refresh();
    setInterval(refresh, 2000);
  </script>
</body>
</html>
)HTML";
