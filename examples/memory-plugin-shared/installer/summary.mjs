import { ALIASES, CLI_PACKAGE } from "./catalog.mjs";

// The order the bash installer printed next steps in.
export const NEXT_STEPS_ORDER = Object.freeze([
  "claude", "codex", "cursor", "trae", "trae-cn", "zcode", "kimicode", "antigravity", "copilot", "codebuddy", "qoder",
  "opencode", "pi", "dsh", "dsh-desktop", "cli",
]);

/** The onboarding guide on the docs host the downloads came from; other download locations fall back by language. */
export function onboardingUrl(downloadBase, lang) {
  const language = lang === "zh" ? "zh" : "en";
  let host = "docs.openviking.ai";
  const base = String(downloadBase || "");
  if (/:\/\/docs\.openviking\.net(\/|$)/u.test(base)) host = "docs.openviking.net";
  else if (/:\/\/docs\.openviking\.ai(\/|$)/u.test(base)) host = "docs.openviking.ai";
  else if (language === "zh") host = "docs.openviking.net";
  return `https://${host}/agents/${language}/onboarding.md`;
}

export function nextStepLines(t, step, { bold = "", reset = "" } = {}) {
  const lines = ["", `  ${bold}${step.title}${reset}`];
  lines.push(`    ${t("Next:", "下一步：")} ${step.next ?? ""}`);
  lines.push(`    ${t("Updates:", "更新：")} ${step.updates ?? ""}`);
  if (step.verify) lines.push(`    ${t("Verify:", "驗證：")} ${step.verify}`);
  lines.push(`    ${t("Uninstall:", "解除安裝：")} ${step.uninstall ?? ""}`);
  return lines;
}

/**
 * --uninstall leaves the hosts whose catalog entry says `uninstall: "printed"` alone: it says so and prints the
 * Uninstall line the install summary gives for each (the CLI's from catalog data, as nothing was installed in this run).
 */
export async function printManualUninstalls(ctx, selections, moduleFor) {
  const { t } = ctx;
  const lines = [];
  for (const given of selections) {
    if (given.spec.uninstall !== "printed") continue;
    // TraeCode CLI 2.0: the uninstall removed its legacy hooks, not the Codex-format plugin, which its CLI removes.
    const sel = given.publicId === "trae-cli" && !given.bin
      ? { ...given, bin: ALIASES["trae-cli"].bins.find((bin) => ctx.hasCli(bin)) || ALIASES["trae-cli"].defaultBin }
      : given;
    const step = await moduleFor(sel).nextSteps(ctx, sel);
    const command = step?.uninstall || (sel.id === "cli" ? `npm uninstall -g ${CLI_PACKAGE}` : "");
    lines.push(`${step?.title || sel.label}: ${command || t(`${sel.label} was not found on this computer.`, `這臺電腦上未找到 ${sel.label}。`)}`);
  }
  if (!lines.length) return;
  ctx.warn(t("The installer does not remove these; uninstall them yourself with:", "以下工具不由安裝程式解除安裝，請自行執行："));
  for (const line of lines) ctx.stdout(`      ${line}\n`);
}

export function printSummary(ctx, run) {
  const { t } = ctx;
  const out = run.io.stdout;
  const bold = run.io.color ? "\u001b[1m" : "";
  const reset = run.io.color ? "\u001b[0m" : "";
  const beta = ctx.platform.isWindows ? ` · ${t("Windows (Beta)", "Windows（Beta）")}` : "";
  ctx.heading(`${t("Done", "完成")}${beta}`);
  if (ctx.state.release?.version) ctx.info(`${t("Release:", "釋出版本：")} ${ctx.state.release.version}`);
  ctx.info(`${t("Credentials:", "憑據：")} ${ctx.paths.ovcliConf}`);
  ctx.info(t("Reconfigure later by re-running this installer.", "之後可重跑本安裝指令碼重新配置。"));
  for (const step of ctx.records.nextSteps) {
    for (const line of nextStepLines(t, step, { bold, reset })) out.write(`${line}\n`);
  }
  out.write("\n");
  // The launcher sets this only when it installed Node.js in this run. Running
  // terminals and editors keep the PATH they started with, and the hooks of
  // agents started from them would not find node.
  if (ctx.platform.isWindows && ctx.platform.getEnv("OPENVIKING_NODE_SOURCE")) {
    ctx.warn(t(
      "Node.js was just installed: close and reopen your terminals and editors (such as VS Code) before restarting your agents, so they can find node.",
      "剛安裝了 Node.js：請先關閉並重新開啟終端和編輯器（如 VS Code），再重啟 Agent，它們才能找到 node。",
    ));
  }
  if (ctx.records.notDone.length) {
    ctx.warn(t("Not done:", "未完成："));
    for (const line of ctx.records.notDone) if (line) out.write(`      - ${line}\n`);
  }
  ctx.info(`${t("Onboarding guide (for your agent):", "接入引導（給 Agent 看）：")} ${onboardingUrl(ctx.state.downloadBase, ctx.lang)}`);
  // One install command serves every edition; the prompt the user pasted names
  // the guide for theirs (the team edition has its own), so it wins over ours.
  ctx.info(t("Using another edition of the guide (such as the team edition)? Follow the link in your prompt instead.", "用的是另一版接入引導（例如團隊版）？以提示詞裡給的連結為準。"));
}
