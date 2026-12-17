import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="맛드라이브 3D: 반응속도 탁구", layout="centered")
st.title("맛드라이브 3D: 반응속도 탁구")

game_html = """
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<style>
  body {
    margin: 0;
    background: #0f141c;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    font-family: 'Malgun Gothic', sans-serif;
    color: white;
    user-select: none;
    overflow: hidden;
  }
  canvas {
    background: radial-gradient(circle at 50% 30%, #1d283a 0%, #0d121a 100%);
    border-radius: 14px;
    box-shadow: 0 12px 40px rgba(0,0,0,0.7);
    cursor: none;
  }
</style>
</head>
<body>
<canvas id="game" width="760" height="580"></canvas>
<script>
const canvas = document.getElementById('game');
const ctx = canvas.getContext('2d');
const W = canvas.width, H = canvas.height;

// 웹 오디오 합성 사운드
let audioCtx = null;
function initAudio() {
  if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  if (audioCtx.state === 'suspended') audioCtx.resume();
}
function playSound(freqStart, freqEnd, duration, vol = 0.25) {
  if (!audioCtx) return;
  const osc = audioCtx.createOscillator();
  const gain = audioCtx.createGain();
  osc.type = 'sine';
  const now = audioCtx.currentTime;
  osc.frequency.setValueAtTime(freqStart, now);
  osc.frequency.exponentialRampToValueAtTime(freqEnd, now + duration);
  gain.gain.setValueAtTime(vol, now);
  gain.gain.exponentialRampToValueAtTime(0.001, now + duration);
  osc.connect(gain);
  gain.connect(audioCtx.destination);
  osc.start(now);
  osc.stop(now + duration);
}

// 3D -> 2D 원근 투영 함수
// 세계 좌표계:
// x: -1.5 ~ 1.5 (좌우, 탁구대 폭 -1 ~ 1)
// y: 0 ~ 1.0 (높이, 탁구대 표면 = 0)
// z: 0 (내 쪽 끝) ~ 1.0 (AI 쪽 끝)
const TABLE_HALF_W = 1.0;
const TABLE_LEN = 1.0;

function project(x, y, z) {
  // 카메라 위치: 내 뒤쪽 약간 위 (x=0, y=0.65, z=-0.55)
  const camZ = -0.58;
  const camY = 0.62;
  const fov = 540;
  const dist = Math.max(0.15, z - camZ);
  const scale = fov / dist;
  const sx = W / 2 + x * scale;
  const sy = H * 0.23 + (camY - y) * scale;
  return { x: sx, y: sy, s: scale };
}

const DIFFS = {
  easy:   { name: '초급', aiSpeed: 0.022, aiPower: [0.012, 0.015], aiSpin: 0.0004, driveChance: 0.20, color: '#2878d2' },
  normal: { name: '중급', aiSpeed: 0.036, aiPower: [0.015, 0.019], aiSpin: 0.0009, driveChance: 0.42, color: '#dc821e' },
  hard:   { name: '고급', aiSpeed: 0.052, aiPower: [0.018, 0.023], aiSpin: 0.0015, driveChance: 0.65, color: '#c83232' }
};

let state = 'menu';
let currentDiff = 'normal';
let playerScore = 0, aiScore = 0, pointsPlayed = 0;
let serveTurn = 'player', winnerText = '';
let feedback = '', feedbackColor = '#fff', feedbackTimer = 0;
let hitWindowStart = 0, aiServeDelay = 0;

let mx = W / 2, my = H * 0.72;
const player = { x: 0, y: 0.22, z: 0.02, vx: 0, px: 0, swing: 0 };
const ai = { x: 0, y: 0.22, z: 0.98, swing: 0 };
const ball = {
  x: 0, y: 0.25, z: 0.08,
  vx: 0, vy: 0, vz: 0, spin: 0,
  r: 0.035, inPlay: false, lastHitter: null,
  isDrive: false, trail: []
};

const btns = [
  { key: 'easy', label: '초급 (EASY)', x: W/2 - 125, y: 250, w: 250, h: 56, color: '#2878d2' },
  { key: 'normal', label: '중급 (NORMAL)', x: W/2 - 125, y: 320, w: 250, h: 56, color: '#dc821e' },
  { key: 'hard', label: '고급 (HARD)', x: W/2 - 125, y: 390, w: 250, h: 56, color: '#c83232' }
];

function resetBall(server) {
  ball.x = 0; ball.y = 0.28;
  ball.vx = 0; ball.vy = 0; ball.vz = 0; ball.spin = 0;
  ball.inPlay = false; ball.lastHitter = null; ball.isDrive = false; ball.trail = [];
  ball.z = server === 'player' ? 0.1 : 0.9;
}

function showMsg(txt, color) {
  feedback = txt; feedbackColor = color; feedbackTimer = 60;
}

function startGame(key) {
  currentDiff = key;
  playerScore = 0; aiScore = 0; pointsPlayed = 0;
  serveTurn = 'player';
  resetBall('player');
  state = 'playing';
}

function scorePoint(scorer, customMsg) {
  if (scorer === 'player') {
    playerScore++; playSound(500, 900, 0.2, 0.25); showMsg(customMsg || '득점! (+1)', '#32ff64');
  } else {
    aiScore++; playSound(320, 140, 0.25, 0.25); showMsg(customMsg || '실점...', '#ff5a5a');
  }
  pointsPlayed++;
  if (playerScore >= 11 && playerScore - aiScore >= 2) { state = 'gameover'; winnerText = '플레이어 승리!'; }
  else if (aiScore >= 11 && aiScore - playerScore >= 2) { state = 'gameover'; winnerText = 'AI 승리!'; }

  if (playerScore >= 10 && aiScore >= 10) serveTurn = serveTurn === 'player' ? 'ai' : 'player';
  else if (pointsPlayed % 2 === 0) serveTurn = serveTurn === 'player' ? 'ai' : 'player';
  resetBall(serveTurn);
}

canvas.addEventListener('mousemove', e => {
  const rect = canvas.getBoundingClientRect();
  mx = e.clientX - rect.left;
  my = e.clientY - rect.top;
});

canvas.addEventListener('mousedown', () => {
  initAudio();
  if (state === 'menu') {
    for (const b of btns) {
      if (mx >= b.x && mx <= b.x + b.w && my >= b.y && my <= b.y + b.h) {
        playSound(520, 220, 0.07); startGame(b.key); return;
      }
    }
  } else if (state === 'gameover') {
    state = 'menu';
  } else if (state === 'playing') {
    player.swing = 1.0; // 라켓 스윙 모션 발동
    if (!ball.inPlay && serveTurn === 'player') {
      ball.inPlay = true; ball.lastHitter = 'player'; ball.isDrive = false;
      ball.vz = 0.017;
      ball.vx = (player.x) * 0.018;
      ball.vy = 0.016;
      ball.spin = player.vx * 0.008;
      playSound(520, 220, 0.07); showMsg('서브!', '#fff');
    } else if (ball.inPlay && ball.lastHitter === 'ai' && ball.z < 0.36) {
      const dx = Math.abs(ball.x - player.x);
      const dy = Math.abs(ball.y - player.y);
      if (dx < 0.38 && dy < 0.42) {
        const rt = hitWindowStart > 0 ? Math.floor(performance.now() - hitWindowStart) : 500;
        const wasDrive = ball.isDrive;
        const speed = wasDrive ? 0.025 : (rt < 350 ? 0.023 : 0.020);
        ball.vz = speed;
        ball.vx = (ball.x - player.x) * 0.045 + player.vx * 0.08;
        ball.spin = player.vx * 0.014;
        ball.vy = 0.017;
        ball.lastHitter = 'player';
        ball.isDrive = true;
        playSound(880, 180, 0.12, 0.36);
        if (wasDrive) showMsg(`카운터 드라이브! ${rt}ms`, '#ffd700');
        else if (rt < 300) showMsg(`PERFECT 드라이브! ${rt}ms`, '#ffd700');
        else showMsg(`FAST 드라이브! ${rt}ms`, '#32ff64');
        hitWindowStart = 0;
      }
    }
  }
});

// 3D 탁구채(라켓) 그리기 함수
function drawRacket(p, rubberColor, sideColor, isPlayer) {
  const pos = project(p.x, p.y, p.z);
  const scale = pos.s * 0.11;
  ctx.save();
  ctx.translate(pos.x, pos.y);

  // 스윙 & 좌우 이동에 따른 기울기
  const tilt = (isPlayer ? p.vx * 4.5 : 0) + (isPlayer ? -p.swing * 0.45 : p.swing * 0.45);
  ctx.rotate(tilt);

  // 클릭 스윙 시 라켓이 살짝 앞으로 기울어져 납작해지는 3D 효과
  const pitch = isPlayer ? (1 - p.swing * 0.35) : (1 - p.swing * 0.25);
  ctx.scale(1, pitch);

  // 1) 나무 손잡이 (우드 핸들)
  const handleW = scale * 0.34;
  const handleH = scale * 1.15;
  ctx.fillStyle = '#c88c50';
  ctx.beginPath();
  ctx.roundRect(-handleW/2, scale * 0.65, handleW, handleH, handleW * 0.3);
  ctx.fill();
  ctx.strokeStyle = '#6e4722';
  ctx.lineWidth = Math.max(1.5, scale * 0.04);
  ctx.stroke();

  // 손잡이 줄무늬 디테일
  ctx.fillStyle = '#8b5a2b';
  ctx.fillRect(-handleW/2 + 2, scale * 0.9, handleW - 4, handleH * 0.12);

  // 2) 라켓 옆면 두께 (3D 입체감)
  ctx.fillStyle = sideColor;
  ctx.beginPath();
  ctx.ellipse(0, scale * 0.08, scale * 0.88, scale * 0.95, 0, 0, Math.PI * 2);
  ctx.fill();

  // 3) 원형 러버 (앞면)
  const grad = ctx.createRadialGradient(-scale*0.25, -scale*0.25, scale*0.1, 0, 0, scale*0.95);
  grad.addColorStop(0, isPlayer ? '#ff4a4a' : '#4a4a4a');
  grad.addColorStop(1, rubberColor);
  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.ellipse(0, 0, scale * 0.86, scale * 0.92, 0, 0, Math.PI * 2);
  ctx.fill();

  // 라켓 테두리
  ctx.strokeStyle = '#e8d8b8';
  ctx.lineWidth = Math.max(2, scale * 0.055);
  ctx.stroke();

  ctx.restore();
}

function drawTable3D() {
  const fl = project(-TABLE_HALF_W, 0, 0);
  const fr = project(TABLE_HALF_W, 0, 0);
  const bl = project(-TABLE_HALF_W, 0, TABLE_LEN);
  const br = project(TABLE_HALF_W, 0, TABLE_LEN);

  // 탁구대 아래 그림자/다리 느낌
  ctx.fillStyle = '#090d14';
  ctx.beginPath();
  ctx.moveTo(fl.x - 10, fl.y + 35);
  ctx.lineTo(fr.x + 10, fr.y + 35);
  ctx.lineTo(br.x + 10, br.y + 15);
  ctx.lineTo(bl.x - 10, bl.y + 15);
  ctx.closePath();
  ctx.fill();

  // 탁구대 옆면 두께 (앞쪽)
  ctx.fillStyle = '#0d3f73';
  ctx.beginPath();
  ctx.moveTo(fl.x, fl.y);
  ctx.lineTo(fr.x, fr.y);
  ctx.lineTo(fr.x, fr.y + 22);
  ctx.lineTo(fl.x, fl.y + 22);
  ctx.closePath();
  ctx.fill();

  // 탁구대 상판
  const tGrad = ctx.createLinearGradient(0, bl.y, 0, fl.y);
  tGrad.addColorStop(0, '#124e8a');
  tGrad.addColorStop(1, '#1d75c9');
  ctx.fillStyle = tGrad;
  ctx.beginPath();
  ctx.moveTo(fl.x, fl.y);
  ctx.lineTo(fr.x, fr.y);
  ctx.lineTo(br.x, br.y);
  ctx.lineTo(bl.x, bl.y);
  ctx.closePath();
  ctx.fill();

  // 흰색 외곽선
  ctx.strokeStyle = '#f5f8ff';
  ctx.lineWidth = 4;
  ctx.stroke();

  // 중앙 세로선
  const cf = project(0, 0, 0);
  const cb = project(0, 0, TABLE_LEN);
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.moveTo(cf.x, cf.y);
  ctx.lineTo(cb.x, cb.y);
  ctx.stroke();
}

function drawNet3D() {
  const nlB = project(-TABLE_HALF_W - 0.08, 0, 0.5);
  const nrB = project(TABLE_HALF_W + 0.08, 0, 0.5);
  const nlT = project(-TABLE_HALF_W - 0.08, 0.14, 0.5);
  const nrT = project(TABLE_HALF_W + 0.08, 0.14, 0.5);

  // 네트 망
  ctx.fillStyle = 'rgba(220, 230, 245, 0.32)';
  ctx.beginPath();
  ctx.moveTo(nlB.x, nlB.y);
  ctx.lineTo(nrB.x, nrB.y);
  ctx.lineTo(nrT.x, nrT.y);
  ctx.lineTo(nlT.x, nlT.y);
  ctx.closePath();
  ctx.fill();

  // 네트 상단 흰 테이프
  ctx.strokeStyle = '#ffffff';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(nlT.x, nlT.y);
  ctx.lineTo(nrT.x, nrT.y);
  ctx.stroke();

  // 양쪽 기둥
  ctx.strokeStyle = '#9aa8b8';
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(nlB.x, nlB.y); ctx.lineTo(nlT.x, nlT.y);
  ctx.moveTo(nrB.x, nrB.y); ctx.lineTo(nrT.x, nrT.y);
  ctx.stroke();
}

function update() {
  if (state !== 'playing') return;
  const d = DIFFS[currentDiff];

  // 마우스 -> 3D 내 라켓 위치 매핑
  const targetX = (mx - W / 2) / (W * 0.31);
  const targetY = 0.06 + (H - my) / H * 0.52;
  player.x = Math.max(-1.25, Math.min(1.25, targetX));
  player.y = Math.max(0.08, Math.min(0.45, targetY));
  player.vx = player.x - player.px;
  player.px = player.x;

  // 스윙 모션 감쇠
  if (player.swing > 0) player.swing = Math.max(0, player.swing - 0.12);
  if (ai.swing > 0) ai.swing = Math.max(0, ai.swing - 0.12);

  // AI 서브
  if (!ball.inPlay && serveTurn === 'ai') {
    aiServeDelay++;
    ai.x += (0 - ai.x) * 0.08;
    if (aiServeDelay > 50) {
      ball.inPlay = true; ball.lastHitter = 'ai'; ball.isDrive = false;
      ball.vz = -(d.aiPower[0] + Math.random() * (d.aiPower[1] - d.aiPower[0]));
      ball.vx = (Math.random() - 0.5) * 0.015;
      ball.vy = 0.016;
      ball.spin = (Math.random() - 0.5) * d.aiSpin * 2;
      ai.swing = 1.0;
      aiServeDelay = 0; hitWindowStart = performance.now();
      playSound(520, 220, 0.07);
    }
  }

  if (ball.inPlay) {
    if (ball.isDrive) {
      ball.trail.push({ x: ball.x, y: ball.y, z: ball.z });
      if (ball.trail.length > 9) ball.trail.shift();
    } else ball.trail = [];

    ball.vx += ball.spin;
    ball.x += ball.vx;
    ball.y += ball.vy;
    ball.z += ball.vz;
    ball.vy -= 0.00072; // 중력

    // 탁구대 바운드
    if (ball.y <= ball.r && ball.z >= 0 && ball.z <= 1 && Math.abs(ball.x) <= TABLE_HALF_W + 0.08) {
      ball.y = ball.r;
      ball.vy = Math.abs(ball.vy) * 0.78;
      if (ball.vy > 0.004) playSound(300, 120, 0.05, 0.18);
      if (ball.lastHitter === 'ai' && ball.z < 0.5 && hitWindowStart === 0) {
        hitWindowStart = performance.now();
      }
    }

    // 플레이어 라켓 자동 충돌 판정
    if (ball.lastHitter === 'ai' && ball.z <= 0.08 && ball.z >= -0.05 && Math.abs(ball.x - player.x) < 0.25) {
      if (ball.isDrive) {
        scorePoint('ai', '블록 실패! 클릭해서 치세요!');
      } else {
        ball.vz = 0.019;
        ball.vx = (ball.x - player.x) * 0.035 + player.vx * 0.06;
        ball.spin = player.vx * 0.009;
        ball.vy = 0.017;
        ball.lastHitter = 'player';
        ball.isDrive = false;
        player.swing = 0.7;
        hitWindowStart = 0;
        playSound(520, 220, 0.07); showMsg('GOOD!', '#fff');
      }
    }

    // AI 이동 & 타격
    const aiTarget = ball.vz > 0 ? ball.x : 0;
    if (ai.x < aiTarget - 0.03) ai.x += d.aiSpeed;
    else if (ai.x > aiTarget + 0.03) ai.x -= d.aiSpeed;
    ai.x = Math.max(-TABLE_HALF_W, Math.min(TABLE_HALF_W, ai.x));

    if (ball.lastHitter === 'player' && ball.z >= 0.92 && ball.z <= 1.08 && Math.abs(ball.x - ai.x) < 0.28) {
      const doesDrive = Math.random() < d.driveChance;
      ball.isDrive = doesDrive;
      const baseP = d.aiPower[0] + Math.random() * (d.aiPower[1] - d.aiPower[0]);
      ball.vz = -(doesDrive ? baseP * 1.18 : baseP);
      ball.vx = (ball.x - ai.x) * 0.035 + (Math.random() - 0.5) * 0.014;
      ball.spin = (Math.random() - 0.5) * d.aiSpin * (doesDrive ? 3 : 2);
      ball.vy = 0.0165;
      ball.lastHitter = 'ai';
      ai.swing = 1.0;
      hitWindowStart = 0;
      if (doesDrive) {
        playSound(700, 140, 0.14, 0.3);
        showMsg('상대 드라이브! 클릭하세요!', '#ff5a5a');
      } else playSound(520, 220, 0.07);
    }

    // 득실 판정
    if (ball.z < -0.22) scorePoint('ai');
    else if (ball.z > 1.22) scorePoint('player');
    else if (Math.abs(ball.x) > 1.55 || ball.y < -0.25) {
      scorePoint(ball.lastHitter === 'player' ? 'ai' : 'player');
    }
  }
}

function draw() {
  ctx.clearRect(0, 0, W, H);

  drawTable3D();

  // AI 라켓 (네트 뒤)
  if (state !== 'menu') drawRacket(ai, '#1c1c1c', '#a07040', false);

  // 공이 네트 뒤에 있으면 먼저 그림
  const drawBallObj = () => {
    // 그림자
    const sh = project(ball.x, 0, ball.z);
    const shR = Math.max(3, ball.r * sh.s * (1 - Math.min(0.6, ball.y * 0.9)));
    ctx.fillStyle = 'rgba(0,0,0,0.4)';
    ctx.beginPath();
    ctx.ellipse(sh.x, sh.y, shR, shR * 0.4, 0, 0, Math.PI * 2);
    ctx.fill();

    // 드라이브 잔상
    if (ball.isDrive && ball.inPlay) {
      ball.trail.forEach((t, i) => {
        const tp = project(t.x, t.y, t.z);
        const a = (i + 1) / ball.trail.length;
        ctx.fillStyle = `rgba(255, 65, 40, ${a * 0.5})`;
        ctx.beginPath();
        ctx.arc(tp.x, tp.y, Math.max(2, ball.r * tp.s * a), 0, Math.PI * 2);
        ctx.fill();
      });
    }

    // 공 본체
    const bp = project(ball.x, ball.y, ball.z);
    const br = Math.max(3, ball.r * bp.s);
    const bGrad = ctx.createRadialGradient(bp.x - br*0.3, bp.y - br*0.3, br*0.1, bp.x, bp.y, br);
    if (ball.isDrive) {
      bGrad.addColorStop(0, '#fff080');
      bGrad.addColorStop(0.5, '#ff4528');
      bGrad.addColorStop(1, '#aa1500');
    } else {
      bGrad.addColorStop(0, '#fff4cc');
      bGrad.addColorStop(0.6, '#ffa500');
      bGrad.addColorStop(1, '#cc6600');
    }
    ctx.fillStyle = bGrad;
    ctx.beginPath();
    ctx.arc(bp.x, bp.y, br, 0, Math.PI * 2);
    ctx.fill();
  };

  if (state !== 'menu' && ball.z >= 0.5) drawBallObj();

  drawNet3D();

  // 공이 네트 앞에 있으면 네트 위에 그림
  if (state !== 'menu' && ball.z < 0.5) drawBallObj();

  // 내 라켓 (가장 앞쪽)
  if (state !== 'menu') drawRacket(player, '#d92626', '#d4a373', true);

  // 메뉴 화면
  if (state === 'menu') {
    ctx.fillStyle = 'rgba(0,0,0,0.62)';
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#ffd700'; ctx.font = 'bold 40px Malgun Gothic'; ctx.textAlign = 'center';
    ctx.fillText('맛드라이브 3D 탁구', W/2, 165);
    ctx.fillStyle = '#e0e8f5'; ctx.font = '20px Malgun Gothic';
    ctx.fillText('난이도를 선택하세요', W/2, 215);
    for (const b of btns) {
      ctx.fillStyle = b.color;
      ctx.fillRect(b.x, b.y, b.w, b.h);
      ctx.strokeStyle = '#fff'; ctx.lineWidth = 2.5;
      ctx.strokeRect(b.x, b.y, b.w, b.h);
      ctx.fillStyle = '#fff'; ctx.font = 'bold 20px Malgun Gothic';
      ctx.fillText(b.label, W/2, b.y + 35);
    }
    ctx.fillStyle = '#ffd700';
    ctx.beginPath(); ctx.arc(mx, my, 5, 0, Math.PI * 2); ctx.fill();
    return;
  }

  // 스코어보드
  ctx.textAlign = 'center';
  ctx.fillStyle = '#fff'; ctx.font = 'bold 38px Malgun Gothic';
  ctx.fillText(`${aiScore}  :  ${playerScore}`, W/2, 46);
  ctx.fillStyle = '#ffd700'; ctx.font = '16px Malgun Gothic';
  ctx.fillText(serveTurn === 'player' ? '서브: 나 (클릭)' : '서브: AI', W/2, 72);
  ctx.fillStyle = '#b4c8dc'; ctx.textAlign = 'left';
  ctx.fillText(`난이도: ${DIFFS[currentDiff].name}`, 24, 34);

  if (feedbackTimer > 0) {
    ctx.textAlign = 'center'; ctx.fillStyle = feedbackColor; ctx.font = 'bold 26px Malgun Gothic';
    ctx.fillText(feedback, W/2, 128);
    feedbackTimer--;
  }

  ctx.textAlign = 'center'; ctx.fillStyle = '#ffd8a8'; ctx.font = '14px Malgun Gothic';
  ctx.fillText('마우스 이동: 3D 탁구채 / 빨간 공(상대 드라이브): 타이밍 맞춰 클릭해서 맞드라이브!', W/2, H - 16);

  if (state === 'gameover') {
    ctx.fillStyle = 'rgba(0,0,0,0.72)'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#ffd700'; ctx.font = 'bold 42px Malgun Gothic';
    ctx.fillText(winnerText, W/2, H/2 - 20);
    ctx.fillStyle = '#fff'; ctx.font = '20px Malgun Gothic';
    ctx.fillText('클릭하여 난이도 선택으로 돌아가기', W/2, H/2 + 30);
  }
}

function loop() {
  update();
  draw();
  requestAnimationFrame(loop);
}
loop();
</script>
</body>
</html>
"""

components.html(game_html, height=600)
