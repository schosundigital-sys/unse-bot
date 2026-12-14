// 운세의신 정각 예약 – Cloudflare Workers Cron Triggers (무료)
// GitHub 예약 실행은 몇 시간씩 늦어질 수 있어서, 게시 15분 전에 이 워커가 GitHub 작업을 직접 실행시킵니다.
// GitHub 작업은 영상·카드를 만든 뒤 wait 시각까지 기다렸다가 정각에 게시합니다.
// 필요한 비밀값: GH_TOKEN (unse-bot 저장소 Actions 읽기·쓰기 권한만 있는 fine-grained 토큰)

const REPO = "schosundigital-sys/unse-bot";

// cron(UTC) → 실행할 작업
const JOBS = {
  "45 21 * * *": { workflow: "post.yml", slot: "morning", wait: "07:00" }, // 06:45 KST → 07:00 오늘의 운세 + 릴스
  "15 23 * * *": { workflow: "dream.yml", slot: "am", wait: "08:30" },     // 08:15 KST → 08:30 길몽 모음
  "15 8 * * *": { workflow: "post.yml", slot: "evening", wait: "17:30" },  // 17:15 KST → 17:30 내일의 운세
  "45 12 * * *": { workflow: "dream.yml", slot: "pm", wait: "22:00" },     // 21:45 KST → 22:00 꿈 퀴즈
};

async function dispatch(env, job) {
  const url = `https://api.github.com/repos/${REPO}/actions/workflows/${job.workflow}/dispatches`;
  const body = JSON.stringify({ ref: "main", inputs: { slot: job.slot, publish: "true", wait: job.wait } });
  let last = "";
  for (let i = 0; i < 3; i++) {
    const r = await fetch(url, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GH_TOKEN}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "unse-clock",
        "X-GitHub-Api-Version": "2022-11-28",
      },
      body,
    });
    if (r.status === 204) return `ok ${job.workflow} ${job.slot}`;
    last = `${r.status} ${await r.text()}`;
    await new Promise((res) => setTimeout(res, 5000 * (i + 1)));
  }
  throw new Error(`dispatch 실패 ${job.workflow} ${job.slot}: ${last}`);
}

export default {
  async scheduled(event, env, ctx) {
    const job = JOBS[event.cron];
    if (!job) return;
    console.log(await dispatch(env, job));
  },
  // 외부에서 게시를 실행시킬 수 없도록 웹 요청은 받지 않음
  async fetch() {
    return new Response("not found", { status: 404 });
  },
};
