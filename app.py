import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="맛드라이브 3D: 반응속도 탁구", layout="wide")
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
    background: radial-gradient(circle at 50% 25%, #1d283a 0%, #0d121a 100%);
    border-radius: 14px;
    box-shadow: 0 12px 40px rgba(0,0,0,0.7);
    cursor: none;
  }
</style>
</head>
<body>
<canvas id="game" width="960" height="680"></canvas>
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

// 3D -> 2D 원근 투영
const TABLE_HALF_W = 1.0;
const TABLE_LEN = 1.0;
const NET_H = 0.14;

function project(x, y, z) {
  const camZ = -1.95;
  const camY = 1.25;
  const fov = 720;
  const dist = Math.max(0.3, z - camZ);
  const scale = fov / dist;
  const sx = W / 2 + x * scale;
  const sy = H * 0.10 + (camY - y) * scale;
  return { x: sx, y: sy, s: scale };
}

const DIFFS = {
  easy:   { name: '초급', aiSpeed: 0.018, aiPower: [0.011, 0.013], aiSpin: 0.0003, driveChance: 0.20, color: '#2878d2' },
  normal: { name: '중급', aiSpeed: 0.030, aiPower: [0.013, 0.016], aiSpin: 0.0007, driveChance: 0.40, color: '#dc821e' },
  hard:   { name: '고급', aiSpeed: 0.045, aiPower: [0.015, 0.019], aiSpin: 0.0011, driveChance: 0.62, color: '#c83232' }
};

let state = 'menu';
let currentDiff = 'normal';
let playerScore = 0, aiScore = 0, pointsPlayed = 0;
let serveTurn = 'player', winnerText = '';
let feedback = '', feedbackColor = '#fff', feedbackTimer = 0;
let hitWindowStart = 0, aiServeDelay = 0;

let mx = W / 2, my = H * 0.72;
const player = {
  x: 0, y: 0.22, z: 0.0,
  vx: 0, vy: 0, px: 0, py: 0.22,
  swing: 0,
  vyHist: [] // 최근 12프레임 y속도 기록 (커트 인식 범위 확대)
};
const ai = { x: 0, y: 0.22, z: 1.0, swing: 0 };

const ball = {
  x: 0, y: 0.26, z: 0.1,
  prevZ: 0.1,
  vx: 0, vy: 0, vz: 0,
  spinX: 0, topspin: 0,
  r: 0.034, inPlay: false, lastHitter: null,
  shotType: 'normal', // 'normal', 'drive', 'cut'
  trail: [],
  bouncesOnTarget: 0
};

const btns = [
  { key: 'easy', label: '초급 (EASY)', x: W/2 - 135, y: 300, w: 270, h: 60, color: '#2878d2' },
  { key: 'normal', label: '중급 (NORMAL)', x: W/2 - 135, y: 375, w: 270, h: 60, color: '#dc821e' },
  { key: 'hard', label: '고급 (HARD)', x: W/2 - 135, y: 450, w: 270, h: 60, color: '#c83232' }
];

function resetBall(server) {
  ball.x = 0; ball.y = 0.28;
  ball.vx = 0; ball.vy = 0; ball.vz = 0;
  ball.spinX = 0; ball.topspin = 0;
  ball.inPlay = false; ball.lastHitter = null; ball.shotType = 'normal'; ball.trail = [];
  ball.bouncesOnTarget = 0;
  ball.z = server === 'player' ? 0.12 : 0.88;
  ball.prevZ = ball.z;
}

function showMsg(txt, color) {
  feedback = txt; feedbackColor = color; feedbackTimer = 65;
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
    player.swing = 1.0;

    // 1. 플레이어 서브 (상대 코트에 무조건 안정적으로 꽂히도록 조정)
    if (!ball.inPlay && serveTurn === 'player') {
      ball.inPlay = true; ball.lastHitter = 'player'; ball.shotType = 'normal';
      ball.bouncesOnTarget = 0;
      ball.vz = 0.015;
      ball.vx = player.x * 0.008 + player.vx * 0.03;
      ball.vy = 0.0145;
      ball.spinX = Math.max(-0.0008, Math.min(0.0008, player.vx * 0.005));
      ball.topspin = 0.00018;
      playSound(520, 220, 0.07); showMsg('서브!', '#fff');
      return;
    }

    // 2. 랠리 중 타격 (내 코트에 1번 바운드 후)
    if (ball.inPlay && ball.lastHitter === 'ai' && ball.z < 0.45) {
      if (ball.bouncesOnTarget < 1) {
        showMsg('노바운드! 바운드 후 치세요!', '#ffaa33');
        return;
      }
      const dx = Math.abs(ball.x - player.x);
      const dy = Math.abs(ball.y - player.y);
      if (dx < 0.50 && dy < 0.52) {
        const rt = hitWindowStart > 0 ? Math.floor(performance.now() - hitWindowStart) : 500;
        const wasDrive = ball.shotType === 'drive';

        // 최근 12프레임 평균 y속도 & 최저 y속도로 커트 인식 대폭 강화
        const avgVy = player.vyHist.length > 0
          ? player.vyHist.reduce((a, b) => a + b, 0) / player.vyHist.length
          : 0;
        const minVy = player.vyHist.length > 0 ? Math.min(...player.vyHist) : 0;

        const isDownSwing = (avgVy < -0.0003) || (player.vy < -0.0004) || (minVy < -0.0025);
        const isUpSwing = (avgVy > 0.0008) || (player.vy > 0.0010);

        ball.spinX = Math.max(-0.0011, Math.min(0.0011, player.vx * 0.011));

        if (isDownSwing) {
          // 커트 (백스핀): 느리게 떠서 날아감 (상대 드라이브도 커트로 넘길 수 있게 허용)
          ball.shotType = 'cut';
          ball.vz = 0.013;
          ball.vy = 0.0185;
          ball.topspin = -0.00032;
          ball.vx = (ball.x - player.x) * 0.022 + player.vx * 0.035;
          playSound(420, 280, 0.10, 0.28);
          showMsg(`커트(백스핀)! ${rt}ms`, '#66d9ff');
        } else if (isUpSwing || wasDrive) {
          // 드라이브 (탑스핀)
          ball.shotType = 'drive';
          ball.vz = wasDrive ? 0.0195 : 0.0185;
          ball.vy = 0.0155;
          ball.topspin = 0.00058;
          ball.vx = (ball.x - player.x) * 0.028 + player.vx * 0.045;
          playSound(880, 180, 0.12, 0.36);
          if (wasDrive) showMsg(`카운터 드라이브! ${rt}ms`, '#ffd700');
          else showMsg(`드라이브(탑스핀)! ${rt}ms`, '#ff7b54');
        } else {
          // 제자리 클릭: 일반 샷
          ball.shotType = 'normal';
          ball.vz = 0.016;
          ball.vy = 0.016;
          ball.topspin = 0.00018;
          ball.vx = (ball.x - player.x) * 0.024 + player.vx * 0.03;
          playSound(520, 220, 0.07);
          showMsg(`GOOD! ${rt}ms`, '#fff');
        }

        ball.lastHitter = 'player';
        ball.bouncesOnTarget = 0;
        hitWindowStart = 0;
      }
    }
  }
});

// 3D 탁구채 그리기
function drawRacket(p, rubberColor, sideColor, isPlayer) {
  const pos = project(p.x, p.y, p.z);
  const scale = pos.s * 0.125;
  ctx.save();
  ctx.translate(pos.x, pos.y);

  const tilt = (isPlayer ? p.vx * 3.5 : 0) + (isPlayer ? -p.swing * 0.45 : p.swing * 0.45);
  ctx.rotate(tilt);

  const pitch = isPlayer ? (1 - p.swing * 0.35) : (1 - p.swing * 0.25);
  ctx.scale(1, pitch);

  // 나무 손잡이
  const handleW = scale * 0.34;
  const handleH = scale * 1.15;
  ctx.fillStyle = '#c88c50';
  ctx.beginPath();
  ctx.roundRect(-handleW/2, scale * 0.65, handleW, handleH, handleW * 0.3);
  ctx.fill();
  ctx.strokeStyle = '#6e4722';
  ctx.lineWidth = Math.max(1.5, scale * 0.04);
  ctx.stroke();

  ctx.fillStyle = '#8b5a2b';
  ctx.fillRect(-handleW/2 + 2, scale * 0.9, handleW - 4, handleH * 0.12);

  // 옆면 두께
  ctx.fillStyle = sideColor;
  ctx.beginPath();
  ctx.ellipse(0, scale * 0.08, scale * 0.88, scale * 0.95, 0, 0, Math.PI * 2);
  ctx.fill();

  // 원형 러버
  const grad = ctx.createRadialGradient(-scale*0.25, -scale*0.25, scale*0.1, 0, 0, scale*0.95);
  grad.addColorStop(0, isPlayer ? '#ff4a4a' : '#4a4a4a');
  grad.addColorStop(1, rubberColor);
  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.ellipse(0, 0, scale * 0.86, scale * 0.92, 0, 0, Math.PI * 2);
  ctx.fill();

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

  ctx.fillStyle = '#080b12';
  ctx.beginPath();
  ctx.moveTo(fl.x - 10, fl.y + 34);
  ctx.lineTo(fr.x + 10, fr.y + 34);
  ctx.lineTo(br.x + 10, br.y + 12);
  ctx.lineTo(bl.x - 10, bl.y + 12);
  ctx.closePath();
  ctx.fill();

  ctx.fillStyle = '#0c3b6b';
  ctx.beginPath();
  ctx.moveTo(fl.x, fl.y);
  ctx.lineTo(fr.x, fr.y);
  ctx.lineTo(fr.x, fr.y + 18);
  ctx.lineTo(fl.x, fl.y + 18);
  ctx.closePath();
  ctx.fill();

  const tGrad = ctx.createLinearGradient(0, bl.y, 0, fl.y);
  tGrad.addColorStop(0, '#124e8a');
  tGrad.addColorStop(1, '#1e7ad1');
  ctx.fillStyle = tGrad;
  ctx.beginPath();
  ctx.moveTo(fl.x, fl.y);
  ctx.lineTo(fr.x, fr.y);
  ctx.lineTo(br.x, br.y);
  ctx.lineTo(bl.x, bl.y);
  ctx.closePath();
  ctx.fill();

  ctx.strokeStyle = '#f5f8ff';
  ctx.lineWidth = 3.5;
  ctx.stroke();

  const cf = project(0, 0, 0);
  const cb = project(0, 0, TABLE_LEN);
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(cf.x, cf.y);
  ctx.lineTo(cb.x, cb.y);
  ctx.stroke();
}

function drawNet3D() {
  const nlB = project(-TABLE_HALF_W - 0.08, 0, 0.5);
  const nrB = project(TABLE_HALF_W + 0.08, 0, 0.5);
  const nlT = project(-TABLE_HALF_W - 0.08, NET_H, 0.5);
  const nrT = project(TABLE_HALF_W + 0.08, NET_H, 0.5);

  ctx.fillStyle = 'rgba(220, 230, 245, 0.30)';
  ctx.beginPath();
  ctx.moveTo(nlB.x, nlB.y);
  ctx.lineTo(nrB.x, nrB.y);
  ctx.lineTo(nrT.x, nrT.y);
  ctx.lineTo(nlT.x, nlT.y);
  ctx.closePath();
  ctx.fill();

  ctx.strokeStyle = '#ffffff';
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(nlT.x, nlT.y);
  ctx.lineTo(nrT.x, nrT.y);
  ctx.stroke();

  ctx.strokeStyle = '#9aa8b8';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(nlB.x, nlB.y); ctx.lineTo(nlT.x, nlT.y);
  ctx.moveTo(nrB.x, nrB.y); ctx.lineTo(nrT.x, nrT.y);
  ctx.stroke();
}

function update() {
  if (state !== 'playing') return;
  const d = DIFFS[currentDiff];

  // 라켓 자유도
  const targetX = Math.max(-1.6, Math.min(1.6, (mx - W / 2) / (W * 0.28)));
  const targetY = Math.max(0.04, Math.min(0.68, 0.04 + (H - my) / H * 0.65));

  player.x += (targetX - player.x) * 0.22;
  player.y += (targetY - player.y) * 0.22;

  player.vx = player.x - player.px;
  player.vy = player.y - player.py;
  player.px = player.x;
  player.py = player.y;

  // 최근 12프레임 y속도 기록
  player.vyHist.push(player.vy);
  if (player.vyHist.length > 12) player.vyHist.shift();

  if (player.swing > 0) player.swing = Math.max(0, player.swing - 0.12);
  if (ai.swing > 0) ai.swing = Math.max(0, ai.swing - 0.12);

  // AI 서브
  if (!ball.inPlay && serveTurn === 'ai') {
    aiServeDelay++;
    ai.x += (0 - ai.x) * 0.08;
    if (aiServeDelay > 50) {
      ball.inPlay = true; ball.lastHitter = 'ai'; ball.shotType = 'normal';
      ball.bouncesOnTarget = 0;
      ball.vz = -(d.aiPower[0] + Math.random() * (d.aiPower[1] - d.aiPower[0]));
      ball.vx = (Math.random() - 0.5) * 0.010;
      ball.vy = 0.0155;
      ball.spinX = (Math.random() - 0.5) * d.aiSpin * 2;
      ball.topspin = 0.00018;
      ai.swing = 1.0;
      aiServeDelay = 0;
      playSound(520, 220, 0.07);
    }
  }

  if (ball.inPlay) {
    if (ball.shotType !== 'normal') {
      ball.trail.push({ x: ball.x, y: ball.y, z: ball.z });
      if (ball.trail.length > 9) ball.trail.shift();
    } else ball.trail = [];

    ball.prevZ = ball.z;

    ball.vx += ball.spinX;
    ball.vy -= (0.00068 + ball.topspin);
    ball.x += ball.vx;
    ball.y += ball.vy;
    ball.z += ball.vz;

    // 아웃 없음: 좌우/앞뒤 이동 한계를 탁구대 끝 안쪽으로 고정!
    if (ball.x > TABLE_HALF_W - 0.04) {
      ball.x = TABLE_HALF_W - 0.04;
      ball.vx = -Math.abs(ball.vx) * 0.6;
      ball.spinX = 0;
    } else if (ball.x < -TABLE_HALF_W + 0.04) {
      ball.x = -TABLE_HALF_W + 0.04;
      ball.vx = Math.abs(ball.vx) * 0.6;
      ball.spinX = 0;
    }

    // 내가 친 공이 상대 코트 끝(0.96)을 넘어가려 하면 탁구대 끝에 고정시켜 무조건 안쪽에 떨어지게 함
    if (ball.lastHitter === 'player' && ball.z > 0.96) {
      ball.z = 0.96;
      ball.vz = 0;
      ball.vy = Math.min(ball.vy, -0.01);
    }
    // AI가 친 공도 내 코트 끝(0.04)을 넘어가려 하면 고정
    if (ball.lastHitter === 'ai' && ball.z < 0.04) {
      ball.z = 0.04;
      ball.vz = 0;
      ball.vy = Math.min(ball.vy, -0.01);
    }

    // 1. 네트 걸림 판정! (친 사람 실점)
    const crossedNet = (ball.prevZ < 0.5 && ball.z >= 0.5) || (ball.prevZ > 0.5 && ball.z <= 0.5);
    if (crossedNet && ball.y < NET_H + ball.r * 0.5) {
      playSound(180, 90, 0.14, 0.35);
      if (ball.lastHitter === 'player') {
        scorePoint('ai', '네트 걸림! 실점');
      } else {
        scorePoint('player', 'AI 네트 걸림! 득점 (+1)');
      }
      return;
    }

    // 2. 탁구대 바운드 판정
    if (ball.y <= ball.r) {
      ball.y = ball.r;
      ball.vy = Math.abs(ball.vy) * 0.78;
      if (ball.vy > 0.004) playSound(300, 120, 0.05, 0.18);

      if (ball.lastHitter === 'player' && ball.z > 0.5) {
        ball.bouncesOnTarget++;
        // AI가 끝내 못 받고 내 공이 상대 코트에 2번 바운드되면 내 득점!
        if (ball.bouncesOnTarget >= 2) {
          scorePoint('player', 'AI 놓침! 득점 (+1)');
          return;
        }
      } else if (ball.lastHitter === 'ai' && ball.z < 0.5) {
        ball.bouncesOnTarget++;
        if (ball.bouncesOnTarget === 1 && hitWindowStart === 0) {
          hitWindowStart = performance.now();
        }
        // 내가 못 받고 내 코트에 2번 바운드되면 실점!
        if (ball.bouncesOnTarget >= 2) {
          scorePoint('ai', '투바운드! 실점');
          return;
        }
      }
    }

    // 3. 플레이어 라켓 자동 리턴 (일반/커트만 가능, 드라이브는 클릭 필수)
    if (ball.lastHitter === 'ai' && ball.bouncesOnTarget >= 1 && ball.z <= 0.14 && ball.z >= 0.0 && Math.abs(ball.x - player.x) < 0.28) {
      if (ball.shotType === 'drive') {
        scorePoint('ai', '블록 실패! 클릭해서 치세요!');
        return;
      } else {
        ball.vz = 0.016;
        ball.vx = (ball.x - player.x) * 0.024 + player.vx * 0.035;
        ball.spinX = player.vx * 0.005;
        ball.topspin = 0.00018;
        ball.vy = 0.0155;
        ball.lastHitter = 'player';
        ball.bouncesOnTarget = 0;
        ball.shotType = 'normal';
        player.swing = 0.7;
        hitWindowStart = 0;
        playSound(520, 220, 0.07); showMsg('GOOD!', '#fff');
      }
    }

    // 4. AI 이동 & 타격
    const aiTarget = ball.vz > 0 ? ball.x : 0;
    if (ai.x < aiTarget - 0.03) ai.x += d.aiSpeed;
    else if (ai.x > aiTarget + 0.03) ai.x -= d.aiSpeed;
    ai.x = Math.max(-TABLE_HALF_W, Math.min(TABLE_HALF_W, ai.x));

    if (ball.lastHitter === 'player' && ball.bouncesOnTarget >= 1 && ball.z >= 0.85 && Math.abs(ball.x - ai.x) < 0.30) {
      const doesDrive = Math.random() < d.driveChance;
      ball.shotType = doesDrive ? 'drive' : 'normal';
      const baseP = d.aiPower[0] + Math.random() * (d.aiPower[1] - d.aiPower[0]);
      ball.vz = -(doesDrive ? baseP * 1.15 : baseP);
      ball.vx = (ball.x - ai.x) * 0.025 + (Math.random() - 0.5) * 0.009;
      ball.spinX = (Math.random() - 0.5) * d.aiSpin * (doesDrive ? 2.2 : 1.5);
      ball.topspin = doesDrive ? 0.00045 : 0.00018;
      ball.vy = doesDrive ? 0.015 : 0.0155;
      ball.lastHitter = 'ai';
      ball.bouncesOnTarget = 0;
      ai.swing = 1.0;
      hitWindowStart = 0;
      if (doesDrive) {
        playSound(700, 140, 0.14, 0.3);
        showMsg('상대 드라이브! 바운드 후 클릭!', '#ff5a5a');
      } else playSound(520, 220, 0.07);
    }
  }
}

function draw() {
  ctx.clearRect(0, 0, W, H);
  drawTable3D();

  if (state !== 'menu') drawRacket(ai, '#1c1c1c', '#a07040', false);

  const drawBallObj = () => {
    const sh = project(ball.x, 0, ball.z);
    const shR = Math.max(3, ball.r * sh.s * (1 - Math.min(0.6, ball.y * 0.9)));
    ctx.fillStyle = 'rgba(0,0,0,0.4)';
    ctx.beginPath();
    ctx.ellipse(sh.x, sh.y, shR, shR * 0.4, 0, 0, Math.PI * 2);
    ctx.fill();

    if (ball.shotType !== 'normal' && ball.inPlay) {
      const rgb = ball.shotType === 'drive' ? '255, 65, 40' : '80, 200, 255';
      ball.trail.forEach((t, i) => {
        const tp = project(t.x, t.y, t.z);
        const a = (i + 1) / ball.trail.length;
        ctx.fillStyle = `rgba(${rgb}, ${a * 0.5})`;
        ctx.beginPath();
        ctx.arc(tp.x, tp.y, Math.max(2, ball.r * tp.s * a), 0, Math.PI * 2);
        ctx.fill();
      });
    }

    const bp = project(ball.x, ball.y, ball.z);
    const br = Math.max(3, ball.r * bp.s);
    const bGrad = ctx.createRadialGradient(bp.x - br*0.3, bp.y - br*0.3, br*0.1, bp.x, bp.y, br);
    if (ball.shotType === 'drive') {
      bGrad.addColorStop(0, '#fff080'); bGrad.addColorStop(0.5, '#ff4528'); bGrad.addColorStop(1, '#aa1500');
    } else if (ball.shotType === 'cut') {
      bGrad.addColorStop(0, '#e0faff'); bGrad.addColorStop(0.5, '#40c4ff'); bGrad.addColorStop(1, '#006699');
    } else {
      bGrad.addColorStop(0, '#fff4cc'); bGrad.addColorStop(0.6, '#ffa500'); bGrad.addColorStop(1, '#cc6600');
    }
    ctx.fillStyle = bGrad;
    ctx.beginPath();
    ctx.arc(bp.x, bp.y, br, 0, Math.PI * 2);
    ctx.fill();
  };

  if (state !== 'menu' && ball.z >= 0.5) drawBallObj();
  drawNet3D();
  if (state !== 'menu' && ball.z < 0.5) drawBallObj();

  if (state !== 'menu') drawRacket(player, '#d92626', '#d4a373', true);

  if (state === 'menu') {
    ctx.fillStyle = 'rgba(0,0,0,0.62)';
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#ffd700'; ctx.font = 'bold 44px Malgun Gothic'; ctx.textAlign = 'center';
    ctx.fillText('맛드라이브 3D 탁구', W/2, 185);
    ctx.fillStyle = '#e0e8f5'; ctx.font = '22px Malgun Gothic';
    ctx.fillText('난이도를 선택하세요', W/2, 240);
    for (const b of btns) {
      ctx.fillStyle = b.color;
      ctx.fillRect(b.x, b.y, b.w, b.h);
      ctx.strokeStyle = '#fff'; ctx.lineWidth = 2.5;
      ctx.strokeRect(b.x, b.y, b.w, b.h);
      ctx.fillStyle = '#fff'; ctx.font = 'bold 22px Malgun Gothic';
      ctx.fillText(b.label, W/2, b.y + 37);
    }
    ctx.fillStyle = '#ffd700';
    ctx.beginPath(); ctx.arc(mx, my, 6, 0, Math.PI * 2); ctx.fill();
    return;
  }

  ctx.textAlign = 'center';
  ctx.fillStyle = '#fff'; ctx.font = 'bold 40px Malgun Gothic';
  ctx.fillText(`${aiScore}  :  ${playerScore}`, W/2, 50);
  ctx.fillStyle = '#ffd700'; ctx.font = '18px Malgun Gothic';
  ctx.fillText(serveTurn === 'player' ? '서브: 나 (클릭)' : '서브: AI', W/2, 78);
  ctx.fillStyle = '#b4c8dc'; ctx.textAlign = 'left';
  ctx.fillText(`난이도: ${DIFFS[currentDiff].name}`, 28, 38);

  if (feedbackTimer > 0) {
    ctx.textAlign = 'center'; ctx.fillStyle = feedbackColor; ctx.font = 'bold 28px Malgun Gothic';
    ctx.fillText(feedback, W/2, 138);
    feedbackTimer--;
  }

  ctx.textAlign = 'center'; ctx.fillStyle = '#ffd8a8'; ctx.font = '15px Malgun Gothic';
  ctx.fillText('아래로 내리며 클릭: 커트(파랑) / 위로 올리며 클릭: 드라이브(빨강) / 제자리 클릭: 일반 / 네트·투바운드=실점!', W/2, H - 18);

  if (state === 'gameover') {
    ctx.fillStyle = 'rgba(0,0,0,0.72)'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#ffd700'; ctx.font = 'bold 44px Malgun Gothic';
    ctx.fillText(winnerText, W/2, H/2 - 20);
    ctx.fillStyle = '#fff'; ctx.font = '22px Malgun Gothic';
    ctx.fillText('클릭하여 난이도 선택으로 돌아가기', W/2, H/2 + 32);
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

components.html(game_html, height=710)
