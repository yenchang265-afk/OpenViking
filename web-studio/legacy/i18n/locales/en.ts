import activity from './en/activity'
import approvals from './en/approvals'
import arranger from './en/arranger'
import compile from './en/compile'
import dataManagement from './en/data-management'
import gateway from './en/gateway'
import memoryTemplates from './en/memory-templates'
import onboarding from './en/onboarding'
import resources from './en/resources'
import studio from './en/studio'
import mcpTools from './en/user-mcp-tools'
import memoryPolicy from './en/user-memory-policy'
import vikingbot from './en/vikingbot'
import workspace from './en/workspace'

const en = {
  studio,
  approvals,
  onboarding,
  arranger,
  gateway,
  dataManagement,
  compile,
  vikingbot,
  ...workspace,
  ...resources,
  ...activity,
  settings: { ...workspace.settings, mcpTools, memoryPolicy, memoryTemplates },
} as const

export default en
