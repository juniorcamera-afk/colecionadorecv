// Relógio dos robôs do Colecionador 1899: o GitHub atrasa ou pula os horários automáticos,
// então o Cloudflare "aperta o botão" de cada robô na hora certa (horários em UTC).
const REPO = "juniorcamera-afk/colecionadorecv";
const AGENDA = {
  "17 * * * *": ["atualizar.yml"],          // camisas: de hora em hora
  "40 * * * *": ["noticias.yml"],           // notícias: de hora em hora
  "*/10 * * * *": ["achados.yml"],          // achados: fotos e conferência dos links
};

async function disparar(env, arquivo) {
  const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${arquivo}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.RELOGIO_GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "relogio-colecionador1899",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  console.log(arquivo, r.status, r.status === 204 ? "disparado" : await r.text());
  return r.status;
}

export default {
  async scheduled(evento, env, ctx) {
    for (const arquivo of AGENDA[evento.cron] || []) {
      ctx.waitUntil(disparar(env, arquivo));
    }
  },
};
