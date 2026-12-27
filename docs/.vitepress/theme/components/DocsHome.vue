<script setup>
import { computed, ref, onMounted, onBeforeUnmount } from 'vue'
import { useData, withBase } from 'vitepress'
import SideRays from './SideRays.vue'
import { data as catalog } from '../docs-catalog.data'
import './docs-home.css'

const { lang, isDark } = useData()
const zh = computed(() => lang.value.startsWith('zh'))
const locale = computed(() => zh.value ? 'zh' : 'en')
const t = (en, cn) => zh.value ? cn : en
const link = path => withBase(`/${locale.value}/${path}`)
const selected = ref('resources')
const filter = ref('')
const expanded = ref(new Set(['getting-started']))
const copied = ref(false)
const copyError = ref(false)
let copyTimer
function openSection(id) {
  const alias = catalog[locale.value].find(section => section.aliases.includes(id.replace(/^section-/, '')))
  if (alias) id = `section-${alias.id}`
  if (id.startsWith('section-')) expanded.value = new Set([...expanded.value, id.slice(8)])
}
function openHashSection() { openSection(window.location.hash.slice(1)) }
function toggleSection(id, event) {
  if (filter.value) return
  const next = new Set(expanded.value)
  if (event.target.open) next.add(id)
  else next.delete(id)
  expanded.value = next
}
onMounted(() => { openHashSection(); window.addEventListener('hashchange', openHashSection) })
onBeforeUnmount(() => { clearTimeout(copyTimer); window.removeEventListener('hashchange', openHashSection) })
const install = 'npm install -g @openviking/cli'
async function copyInstall() {
  try {
    await navigator.clipboard.writeText(install)
    copied.value = true; copyError.value = false
    clearTimeout(copyTimer)
    copyTimer = setTimeout(() => { copied.value = false }, 2200)
  } catch { copyError.value = true }
}
const context = computed(() => ({
  resources: { name: 'resources/', files: ['project/', '  .abstract.md', '  .overview.md', '  architecture.md'], tag: t('External knowledge', '外部知識') },
  memories: { name: 'user/alice/memories/', files: ['preferences/', '  writing-style.md', 'experiences/', '  debugging.md'], tag: t('Retained experience', '沉澱經驗') },
  agent: { name: 'agent/', files: ['skills/', '  code-review/', '    SKILL.md', 'rules/', '  coding.md'], tag: t('Skills & rules', '技能與規則') }
}[selected.value]))
const atlas = computed(() => catalog[locale.value].map(section => ({ ...section,
  pages: section.pages.filter(page => `${section[locale.value]} ${section.id} ${page.title} ${page.file} ${page.group}`.toLowerCase().includes(filter.value.trim().toLowerCase()))
})).filter(section => section.pages.length))
const total = computed(() => catalog[locale.value].reduce((n, section) => n + section.pages.length, 0))
const shown = computed(() => atlas.value.reduce((n, section) => n + section.pages.length, 0))
const paths = computed(() => [
  { label: t('RETRIEVAL', '檢索'), icon: '↗', title: t('Run your first retrieval', '完成第一次檢索'), description: t('Connect to a service, import a document, and find what matters.', '連線服務，匯入文件，找到所需的上下文。'), href: 'getting-started/quickstart', action: t('Start building', '開始使用'), primary: true },
  { label: 'AGENT', icon: '⌘', title: t('Connect your agent', '接入你的 Agent'), description: t('Add OpenViking context to the tools you already use.', '為正在使用的工具接入 OpenViking 上下文。'), href: 'agents/overview', action: t('Explore integrations', '檢視接入指南') },
  { label: t('FEATURES', '功能'), icon: '{}', title: t('Build a context-aware application', '構建上下文感知應用'), description: t('Choose a workflow for retrieval, memory, skills, or compilation.', '從檢索、記憶、技能或上下文編譯開始。'), href: 'features/resources', action: t('Explore features', '檢視核心功能') }
])
const agents = [
  ['Claude Code', 'claude-code'],
  ['Codex', 'codex'],
  ['Cursor', 'cursor'],
  ['Hermes', 'hermes'],
  ['OpenCode', 'opencode']
]
</script>

<template>
  <div class="docs-home">
    <section class="home-hero" aria-labelledby="home-title">
      <div class="hero-light" aria-hidden="true">
        <SideRays :speed="0.65" :ray-color1="isDark ? '#e7b967' : '#a16207'" :ray-color2="isDark ? '#78aaff' : '#1d4ed8'" :intensity="isDark ? 1.8 : 1.15" :spread="2" :tilt="-8" :saturation="isDark ? 1.1 : 0.9" :blend="0.55" :falloff="1.6" :opacity="isDark ? 0.85 : 0.8" />
      </div>
      <div class="home-shell hero-inner">
        <div class="hero-copy">
          <p class="eyebrow"><span class="status-dot" /> OPENVIKING <span class="eyebrow-separator">/</span> {{ t('DOCUMENTATION', '開發者文件') }}</p>
          <h1 id="home-title">{{ t('Context worth', '讓上下文，') }}<br><em>{{ t('keeping.', '掌握在你自己手裡') }}</em></h1>
          <p class="hero-description">{{ t('The context database for AI agents.', '面向 AI Agent 的上下文資料庫。') }}<br>{{ t('Bring knowledge, memory, and skills into one filesystem. Build the second brain for agent-native teams.', '用一個檔案系統組織知識、記憶和技能，做 Agent-native 團隊的第二大腦。') }}</p>
          <div class="hero-actions">
            <a class="home-button primary" :href="link('getting-started/quickstart')">{{ t('Get started', '快速開始') }} <span aria-hidden="true">↗</span></a>
            <a class="home-button secondary" href="#start-here">{{ t('Choose your path', '選擇使用路徑') }} <span aria-hidden="true">↓</span></a>
          </div>
        </div>
        <div class="context-workspace">
          <div class="workspace-top"><span>OpenViking</span><span class="workspace-caption">{{ t('CONTEXT MODEL', '上下文結構示意') }}</span></div>
          <div class="workspace-body">
            <div class="context-folders" :aria-label="t('Context types', '上下文型別')">
              <span class="tree-root">viking://</span>
              <button v-for="key in ['resources', 'memories', 'agent']" :key="key" :aria-pressed="selected === key" :class="{ selected: selected === key }" @click="selected = key"><svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M2.5 5.5h5l2 2h8v9h-15zM2.5 5.5v-2h5l2 2h8v2" stroke="currentColor" stroke-width="1.2" /></svg>{{ key }}<span aria-hidden="true">↗</span></button>
              <div class="tree-legend"><span class="status-dot" />{{ t('One filesystem', '統一檔案系統') }}</div>
            </div>
            <div class="context-preview" aria-live="polite">
              <div class="file-path">{{ context.name }}</div>
              <div v-for="(file, index) in context.files" :key="index" class="file-line" :style="{ paddingLeft: `${file.length - file.trimStart().length}ch` }"><span aria-hidden="true">{{ file.endsWith('/') ? '⌄' : '─' }}</span><code>{{ file.trim() }}</code><small v-if="selected === 'resources' && file.includes('abstract')">L0</small><small v-else-if="selected === 'resources' && file.includes('overview')">L1</small><small v-else-if="selected === 'resources' && file.endsWith('.md')">L2</small></div>
              <span class="context-tag">{{ context.tag }}</span>
            </div>
          </div>
          <div class="workspace-bottom"><code>ls <span>·</span> tree <span>·</span> read <span>·</span> find</code><span>{{ t('Familiar by design', '像檔案一樣使用') }}</span></div>
        </div>
      </div>
      <div class="home-shell hero-index"><span>01 — {{ t('START HERE', '從這裡開始') }}</span><span>{{ t('A field guide to agent context', 'Agent 上下文使用手冊') }} <span aria-hidden="true">↓</span></span></div>
    </section>

    <div class="home-shell">
      <section id="start-here" class="start-section" :aria-label="t('Choose your path', '選擇使用路徑')">
        <a v-for="path in paths" :key="path.href" :href="link(path.href)" class="path-card" :class="{ featured: path.primary }">
          <div class="path-top"><span>{{ path.label }}</span><span class="path-icon" aria-hidden="true">{{ path.icon }}</span></div>
          <h2>{{ path.title }}</h2><p>{{ path.description }}</p>
          <span class="path-action">{{ path.action }} <span aria-hidden="true">→</span></span>
        </a>
      </section>
      <div class="install-strip">
        <div><span class="status-dot" /><span>{{ t('Have a server? Start with the CLI.', '已有服務？從 CLI 開始。') }}</span><a :href="link('getting-started/cli')">{{ t('Connection guide', '連線指南') }} ↗</a></div>
        <button @click="copyInstall" :aria-label="t('Copy CLI install command', '複製 CLI 安裝命令')"><code><span aria-hidden="true">$ </span>{{ install }}</code><span aria-live="polite">{{ copyError ? t('Select to copy', '請選中複製') : copied ? t('Copied', '已複製') : t('Copy', '複製') }}</span></button>
      </div>

      <section class="integration-strip" :aria-label="t('After the quick start', '首次體驗之後')">
        <div><p class="eyebrow">{{ t('YOUR NEXT STEP', '體驗之後') }}</p><h2>{{ t('Try it on your own work.', '示例跑通了，換成你的任務。') }}</h2><p>{{ t('Check retrieval, cross-session memory, or a compiled output with sources you know.', '用熟悉的資料，驗證檢索、跨會話記憶或編譯結果。') }}</p></div>
        <div class="agent-links"><a :href="link('features/retrieval')">{{ t('Explore scoped retrieval and context assembly', '瞭解路徑檢索、標籤過濾與上下文組裝') }}<span aria-hidden="true">↗</span></a><a :href="link('features/understanding-api')">{{ t('Parse 3D/CAD and 43 multimodal formats', '解析 3D、CAD 圖紙和 43 種多模態檔案') }}<span aria-hidden="true">↗</span></a></div>
      </section>

      <section class="concept-section" aria-labelledby="concept-title">
        <div class="section-intro"><p class="eyebrow">02 — {{ t('THE MENTAL MODEL', '理解工作方式') }}</p><h2 id="concept-title">{{ t('A filesystem you can reason about.', '上下文，像檔案一樣清楚。') }}</h2><p>{{ t('Browse the structure. Read the summary. Load the detail when you need it.', '先看目錄，再讀摘要，需要時才載入全文。') }}</p><a :href="link('concepts/architecture')">{{ t('Concepts and principles', '核心概念與原理') }} ↗</a></div>
        <div class="layer-grid">
          <a :href="link('concepts/context-model')" class="layer-item"><div class="layer-art abstract" aria-hidden="true"><span /><span /></div><div class="layer-heading"><code>L0</code><h3>{{ t('The abstract', '摘要') }}</h3></div><p>{{ t('A short description to decide whether a directory is relevant.', '用一段簡述判斷目錄是否相關。') }}</p><span class="layer-file">.abstract.md <span>↗</span></span></a>
          <a :href="link('concepts/context-model')" class="layer-item"><div class="layer-art overview" aria-hidden="true"><span /><span /><span /><span /></div><div class="layer-heading"><code>L1</code><h3>{{ t('The overview', '概覽') }}</h3></div><p>{{ t('Structure and key points to plan what to read next.', '瞭解結構和要點，決定接下來讀什麼。') }}</p><span class="layer-file">.overview.md <span>↗</span></span></a>
          <a :href="link('concepts/extraction')" class="layer-item"><div class="layer-art detail" aria-hidden="true"><span /><span /><span /><span /><span /><span /></div><div class="layer-heading"><code>L2</code><h3>{{ t('The source', '原文') }}</h3></div><p>{{ t('The full content, retrieved with its surrounding context.', '按需讀取全文，保留內容所在的上下文。') }}</p><span class="layer-file">{{ t('Original content', '原始內容') }} <span>↗</span></span></a>
        </div>
      </section>

      <section class="integration-strip" :aria-label="t('Agent integrations', 'Agent 接入')"><div><p class="eyebrow">03 — {{ t('INTEGRATIONS', 'Agent 生態') }}</p><h2>{{ t('Your agent. With memory.', '你的 Agent，有了記憶。') }}</h2><a :href="link('agents/overview')">{{ t('All integrations', '全部接入方式') }} ↗</a></div><div class="agent-links"><a v-for="agent in agents" :key="agent[0]" :href="link(`agents/${agent[1]}`)">{{ agent[0] }}<span aria-hidden="true">↗</span></a></div></section>

      <section class="integration-strip" :aria-label="t('Deployment and operations', '部署與運維')">
        <div><p class="eyebrow">04 — {{ t('DEPLOYMENT', '部署與運維') }}</p><h2>{{ t('Plan your deployment.', '準備部署。') }}</h2><a :href="link('operate/deployment/self-hosted')">{{ t('Deployment options', '選擇部署方式') }} ↗</a></div>
        <div class="agent-links">
          <a :href="link('reference/config/server')">{{ t('Configuration', '服務端配置') }}<span aria-hidden="true">↗</span></a>
          <a :href="link('operate/security/authentication')">{{ t('Authentication', '身份認證') }}<span aria-hidden="true">↗</span></a>
          <a :href="link('operate/observability/monitoring')">{{ t('Observability', '可觀測性') }}<span aria-hidden="true">↗</span></a>
          <a :href="link('operate/deployment/private-deployment')">{{ t('Enterprise Deployment', '企業私有化部署') }}<span aria-hidden="true">↗</span></a>
        </div>
      </section>

      <section id="explore" class="explore-section" aria-labelledby="explore-title">
        <div class="section-intro"><p class="eyebrow">05 — {{ t('DOCUMENTATION ATLAS', '文件地圖') }}</p><h2 id="explore-title">{{ t('Find your next step.', '按任務查詢文件') }}</h2><p>{{ t('Choose a task, then follow the pages in reading order.', '先選任務，再按組內順序閱讀；介面與欄位集中在參考手冊。') }}</p></div>
        <div class="atlas-layout">
          <aside class="atlas-aside"><label for="doc-filter">{{ t('Find a page', '查詢頁面') }}</label><div class="atlas-input"><span aria-hidden="true">⌕</span><input id="doc-filter" v-model="filter" type="search" :placeholder="t('Title or filename…', '標題或檔名…')" /></div><p class="atlas-count" role="status">{{ filter ? shown : total }} {{ t('pages', '篇文件') }} <span>/ {{ locale.toUpperCase() }}</span></p><nav :aria-label="t('Documentation sections', '文件章節')"><a v-for="section in atlas" :key="section.id" :href="`#section-${section.id}`" @click="openSection(`section-${section.id}`)">{{ section[locale] }}<span>{{ section.pages.length }} {{ t('pages', '篇') }}</span></a><a :href="link('about-us')">{{ t('About Us', '關於我們') }}<span>↗</span></a></nav><a class="atlas-machine" :href="withBase('/llms.txt')"><span>↳ llms.txt</span><span>{{ t('For your agent', '供 Agent 讀取') }} ↗</span></a></aside>
          <div class="atlas-tree"><p v-if="!atlas.length" class="atlas-empty">{{ t('No matching pages. Try “memory”, “API”, or a filename.', '沒有匹配頁面。試試“記憶”“API”或檔名。') }}</p><details v-for="section in atlas" :id="`section-${section.id}`" :key="`${locale}-${section.id}-${!!filter}`" :open="!!filter || expanded.has(section.id)" @toggle="toggleSection(section.id, $event)" class="atlas-group"><summary><span v-for="alias in section.aliases" :id="`section-${alias}`" :key="alias" /><span class="folder-glyph" aria-hidden="true">⌑</span><span><strong>{{ section[locale] }}</strong><small>{{ zh ? section.zhNote : section.enNote }}</small></span><span class="section-count">{{ section.pages.length }} {{ t('pages', '篇') }}</span><span class="expand-glyph" aria-hidden="true">+</span></summary><ul><template v-for="(page, index) in section.pages" :key="page.href"><li v-if="page.group && page.group !== section.pages[index - 1]?.group" class="atlas-subgroup">{{ page.group }}</li><li><a :href="withBase(page.href)"><span class="page-branch" aria-hidden="true">↳</span><span>{{ page.title }}</span><span class="page-arrow" aria-hidden="true">↗</span></a></li></template></ul></details></div>
        </div>
      </section>
      <section class="home-closing"><div><p class="eyebrow">06 — {{ t('BUILT IN THE OPEN', '開源共建') }}</p><h2>{{ t('Keep exploring.', '繼續探索。') }}</h2><p>{{ t('Read the source, ask a question, or help shape what comes next.', '讀原始碼、提問題，或參與後續演進。') }}</p></div><div><a href="https://github.com/volcengine/OpenViking">GitHub <span>↗</span></a><a href="https://github.com/volcengine/OpenViking/releases">{{ t('Releases', '釋出日誌') }} <span>↗</span></a><a :href="link('about-us')">{{ t('About Us', '關於與社群') }} <span>↗</span></a></div></section>
    </div>
  </div>
</template>
