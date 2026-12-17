import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="맛드라이브: 반응속도 탁구", layout="centered")
st.title("맛드라이브: 반응속도 탁구")

game_html = """
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<style>
  body {
    margin: 0;
    background: #191e28;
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
    background: #191e28;
    border-radius: 12px;
    box-shadow: 0 8px 30px rgba(0,0,0,0.6);
    cursor: none;
  }
</style>
</head>
<body>
<canvas id="game" width="560" height="720"></canvas>
<script>
const canvas = document.getElementById('game');
const ctx = canvas.getContext('2d');
const W = canvas.width, H = canvas.height;

// 웹 오디오 합성 사운드 (외부 파일 불필요)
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

const TABLE_W = 420, TABLE_H = 580;
const TABLE_X = (W - TABLE_W) / 2, TABLE_Y = (H - TABLE_H) / 2;

const DIFFS = {
  easy:   { name: '초급', aiSpeed: 3.5, aiPower: [6.5, 8.5], aiSpin: 0.04, driveChance: 0.20, color: '#2878d2' },
  normal: { name: '중급', aiSpeed: 5.5, aiPower: [8.5, 11],  aiSpin: 0.12, driveChance: 0.40, color: '#dc821e' },
  hard:   { name: '고급', aiSpeed: 7.8, aiPower: [10.5, 13.5], aiSpin: 0.22, driveChance: 0.65, color: '#c83232' }
};

let state = 'menu'; // menu, playing, gameover
let currentDiff = 'normal';
let playerScore = 0, aiScore = 0, pointsPlayed = 0;
let serveTurn = 'player', winnerText = '';
let feedback = '', feedbackColor = '#fff', feedbackTimer = 0;
let hitWindowStart = 0, aiServeDelay = 0;

let mx = W / 2, my = H - 100;
const player = { x: W / 2, y: TABLE_Y + TABLE_H - 35, w: 80, h: 16, vx: 0, vy: 0, px: W / 2, py: TABLE_Y + TABLE_H - 35 };
const ai = { x: W / 2, y: TABLE_Y + 35, w: 80, h: 16 };
const ball = { x: W / 2, y: H - 100, z: 25, vx: 0, vy: 0, vz: 0, spin: 0, r: 10, inPlay: false, lastHitter: null, isDrive: false, trail: [] };

const btns = [
  { key: 'easy', label: '초급 (EASY)', x: W/2 - 120, y: 310, w: 240, h: 55, color: '#2878d2' },
  { key: 'normal', label: '중급 (NORMAL)', x: W/2 - 120, y: 380, w: 240, h: 55, color: '#dc821e' },
  { key: 'hard', label: '고급 (HARD)', x: W/2 - 120, y: 450, w: 240, h: 55, color: '#c83232' }
];

function resetBall(server) {
  ball.x = W / 2; ball.z = 25; ball.vx = 0; ball.vy = 0; ball.vz = 0;
  ball.spin = 0; ball.inPlay = false; ball.lastHitter = null; ball.isDrive = false; ball.trail = [];
  ball.y = server === 'player' ? TABLE_Y + TABLE_H - 55 : TABLE_Y + 55;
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
    if (!ball.inPlay && serveTurn === 'player') {
      ball.inPlay = true; ball.lastHitter = 'player'; ball.isDrive = false;
      ball.vy = -9; ball.vx = (mx - W/2) * 0.04; ball.vz = 5; ball.spin = player.vx * 0.02;
      playSound(520, 220, 0.07); showMsg('서브!', '#fff');
    } else if (ball.inPlay && ball.lastHitter === 'ai' && ball.y > H/2 + 60) {
      const dist = Math.hypot(ball.x - player.x, ball.y - player.y);
      if (dist < 115) {
        const rt = hitWindowStart > 0 ? Math.floor(performance.now() - hitWindowStart) : 500;
        const wasDrive = ball.isDrive;
        const power = wasDrive ? 14.5 : (rt < 350 ? 13.5 : 11.5);
        ball.vy = -power;
        ball.vx = (ball.x - player.x) * 0.16 + player.vx * 0.22;
        ball.spin = player.vx * 0.035;
        ball.vz = 5.5;
        ball.lastHitter = 'player';
        ball.isDrive = true;
        playSound(850, 180, 0.12, 0.35);
        if (wasDrive) showMsg(`카운터 드라이브! ${rt}ms`, '#ffd700');
        else if (rt < 300) showMsg(`PERFECT 드라이브! ${rt}ms`, '#ffd700');
        else showMsg(`FAST 드라이브! ${rt}ms`, '#32ff64');
        hitWindowStart = 0;
      }
    }
  }
});

function update() {
  if (state !== 'playing') return;
  const d = DIFFS[currentDiff];

  player.x = Math.max(TABLE_X - 30, Math.min(TABLE_X + TABLE_W + 30, mx));
  player.y = Math.max(H/2 + 60, Math.min(H - 35, my));
  player.vx = player.x - player.px; player.vy = player.y - player.py;
  player.px = player.x; player.py = player.y;

  if (!ball.inPlay && serveTurn === 'ai') {
    aiServeDelay++;
    ai.x += (W/2 - ai.x) * 0.1;
    if (aiServeDelay > 50) {
      ball.inPlay = true; ball.lastHitter = 'ai'; ball.isDrive = false;
      ball.vy = d.aiPower[0] + Math.random() * (d.aiPower[1] - d.aiPower[0]);
      ball.vx = (Math.random() - 0.5) * 6;
      ball.spin = (Math.random() - 0.5) * d.aiSpin * 2;
      ball.vz = 4.8; aiServeDelay = 0; hitWindowStart = performance.now();
      playSound(520, 220, 0.07);
    }
  }

  if (ball.inPlay) {
    if (ball.isDrive) {
      ball.trail.push({ x: ball.x, y: ball.y, z: ball.z });
      if (ball.trail.length > 8) ball.trail.shift();
    } else ball.trail = [];

    ball.vx += ball.spin;
    ball.x += ball.vx; ball.y += ball.vy; ball.z += ball.vz; ball.vz -= 0.34;

    if (ball.z <= 0) {
      ball.z = 0; ball.vz = Math.abs(ball.vz) * 0.72;
      if (ball.vz > 1.5) playSound(300, 120, 0.05, 0.18);
      if (ball.lastHitter === 'ai' && ball.y > H/2 && hitWindowStart === 0) hitWindowStart = performance.now();
    }

    // 플레이어 라켓 충돌
    if (ball.lastHitter === 'ai' && Math.abs(ball.y - player.y) < 20 && Math.abs(ball.x - player.x) < player.w/2 + ball.r) {
      if (ball.isDrive) {
        scorePoint('ai', '블록 실패! 클릭해서 치세요!');
      } else {
        ball.vy = -Math.max(9.5, Math.abs(ball.vy) * 1.05 + Math.abs(player.vy) * 0.18);
        ball.vx = (ball.x - player.x) * 0.14 + player.vx * 0.18;
        ball.spin = player.vx * 0.025; ball.vz = 5; ball.lastHitter = 'player'; ball.isDrive = false;
        hitWindowStart = 0; playSound(520, 220, 0.07); showMsg('GOOD!', '#fff');
      }
    }

    // AI 이동 및 타격
    const targetX = ball.vy < 0 ? ball.x : W / 2;
    if (ai.x < targetX - 8) ai.x += d.aiSpeed;
    else if (ai.x > targetX + 8) ai.x -= d.aiSpeed;
    ai.x = Math.max(TABLE_X, Math.min(TABLE_X + TABLE_W, ai.x));

    if (ball.lastHitter === 'player' && Math.abs(ball.y - ai.y) < 20 && Math.abs(ball.x - ai.x) < ai.w/2 + ball.r) {
      const doesDrive = Math.random() < d.driveChance;
      ball.isDrive = doesDrive;
      const baseP = d.aiPower[0] + Math.random() * (d.aiPower[1] - d.aiPower[0]);
      ball.vy = doesDrive ? baseP * 1.2 : baseP;
      ball.vx = (ball.x - ai.x) * 0.14 + (Math.random() - 0.5) * 5;
      ball.spin = (Math.random() - 0.5) * d.aiSpin * (doesDrive ? 3 : 2);
      ball.vz = 5; ball.lastHitter = 'ai'; hitWindowStart = 0;
      if (doesDrive) { playSound(700, 140, 0.14, 0.3); showMsg('상대 드라이브! 클릭하세요!', '#ff5a5a'); }
      else playSound(520, 220, 0.07);
    }

    if (ball.y > H) scorePoint('ai');
    else if (ball.y < 0) scorePoint('player');
    else if (ball.x < TABLE_X - 70 || ball.x > TABLE_X + TABLE_W + 70) scorePoint(ball.lastHitter === 'player' ? 'ai' : 'player');
  }
}

function draw() {
  ctx.clearRect(0, 0, W, H);
  // 탁구대
  ctx.fillStyle = '#145aa0'; ctx.fillRect(TABLE_X, TABLE_Y, TABLE_W, TABLE_H);
  ctx.strokeStyle = '#f0f0f0'; ctx.lineWidth = 4; ctx.strokeRect(TABLE_X, TABLE_Y, TABLE_W, TABLE_H);
  ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(W/2, TABLE_Y); ctx.lineTo(W/2, TABLE_Y + TABLE_H); ctx.stroke();
  // 네트
  ctx.fillStyle = '#ccc'; ctx.fillRect(TABLE_X - 12, H/2 - 4, TABLE_W + 24, 8);

  if (state === 'menu') {
    ctx.fillStyle = 'rgba(0,0,0,0.65)'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#ffd700'; ctx.font = 'bold 38px Malgun Gothic'; ctx.textAlign = 'center';
    ctx.fillText('맛드라이브 탁구', W/2, 200);
    ctx.fillStyle = '#fff'; ctx.font = '20px Malgun Gothic';
    ctx.fillText('난이도를 선택하세요', W/2, 255);
    for (const b of btns) {
      ctx.fillStyle = b.color;
      ctx.fillRect(b.x, b.y, b.w, b.h);
      ctx.strokeStyle = '#fff'; ctx.lineWidth = 2; ctx.strokeRect(b.x, b.y, b.w, b.h);
      ctx.fillStyle = '#fff'; ctx.font = 'bold 20px Malgun Gothic';
      ctx.fillText(b.label, W/2, b.y + 34);
    }
    // 커서 표시
    ctx.fillStyle = '#ffd700'; ctx.beginPath(); ctx.arc(mx, my, 5, 0, Math.PI*2); ctx.fill();
    return;
  }

  // 라켓
  const drawPaddle = (p, color) => {
    ctx.fillStyle = color; ctx.fillRect(p.x - p.w/2, p.y - p.h/2, p.w, p.h);
    ctx.strokeStyle = '#fff'; ctx.lineWidth = 2; ctx.strokeRect(p.x - p.w/2, p.y - p.h/2, p.w, p.h);
  };
  drawPaddle(player, '#dc3232');
  drawPaddle(ai, '#282828');

  // 드라이브 잔상
  if (ball.isDrive && ball.inPlay) {
    ball.trail.forEach((t, i) => {
      const a = (i + 1) / ball.trail.length;
      ctx.fillStyle = `rgba(255,60,40,${a * 0.5})`;
      ctx.beginPath(); ctx.arc(t.x, t.y - t.z, ball.r * a, 0, Math.PI * 2); ctx.fill();
    });
  }

  // 그림자 & 공
  ctx.fillStyle = 'rgba(0,0,0,0.35)';
  ctx.beginPath(); ctx.ellipse(ball.x, ball.y + 8, Math.max(4, ball.r - ball.z*0.08), 5, 0, 0, Math.PI*2); ctx.fill();
  const dr = ball.r + ball.z * 0.1;
  ctx.fillStyle = ball.isDrive ? '#ff3c28' : '#ffa500';
  ctx.beginPath(); ctx.arc(ball.x, ball.y - ball.z, dr, 0, Math.PI * 2); ctx.fill();
  if (ball.isDrive) { ctx.strokeStyle = '#ffd700'; ctx.lineWidth = 2; ctx.stroke(); }

  // 스코어보드
  ctx.textAlign = 'center';
  ctx.fillStyle = '#fff'; ctx.font = 'bold 36px Malgun Gothic';
  ctx.fillText(`${aiScore}  :  ${playerScore}`, W/2, 42);
  ctx.fillStyle = '#ffd700'; ctx.font = '16px Malgun Gothic';
  ctx.fillText(serveTurn === 'player' ? '서브: 나 (클릭)' : '서브: AI', W/2, 65);
  ctx.fillStyle = '#b4c8dc'; ctx.textAlign = 'left';
  ctx.fillText(`난이도: ${DIFFS[currentDiff].name}`, 20, 32);

  if (feedbackTimer > 0) {
    ctx.textAlign = 'center'; ctx.fillStyle = feedbackColor; ctx.font = 'bold 24px Malgun Gothic';
    ctx.fillText(feedback, W/2, H/2 - 55);
    feedbackTimer--;
  }

  ctx.textAlign = 'center'; ctx.fillStyle = '#ffd8a8'; ctx.font = '13px Malgun Gothic';
  ctx.fillText('빨간 공(상대 드라이브)은 꼭 클릭해서 맞드라이브로 받아치세요!', W/2, H - 15);

  if (state === 'gameover') {
    ctx.fillStyle = 'rgba(0,0,0,0.7)'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#ffd700'; ctx.font = 'bold 38px Malgun Gothic';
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

components.html(game_html, height=740)
