import type {
  TaskRecord,
  TaskStatus,
} from '#legacy/features/workbench/tasks/lib/task-record'
import {
  isActiveTaskStatus,
  normalizeTasks,
} from '#legacy/features/workbench/tasks/lib/task-record'
import { getOvResult, getTasks } from '#legacy/shared/api/ov-client/index'

export type TaskStatusFilter = Exclude<TaskStatus, 'unknown'> | 'all'

export type TaskTypeFilter =
  | 'compile'
  | 'add_resource'
  | 'add_skill'
  | 'admin_reindex'
  | 'connector_import'
  | 'session_commit'
  | 'snapshot_restore_reindex'
  | 'all'

export const MAX_TASKS = 200
export const ACTIVE_TASK_POLL_MS = 10_000
export const IDLE_TASK_POLL_MS = 60_000

// Poll fast only while work is in flight; the slow idle poll still picks up
// tasks started outside this page (CLI, SDK, another tab).
export function getTaskListRefetchInterval(
  tasks: readonly { status?: string }[] | undefined,
): number {
  return tasks?.some((task) => isActiveTaskStatus(task.status))
    ? ACTIVE_TASK_POLL_MS
    : IDLE_TASK_POLL_MS
}

export async function fetchTasks(
  taskType: TaskTypeFilter,
  status: TaskStatusFilter,
): Promise<TaskRecord[]> {
  const result = await getOvResult<unknown>(
    getTasks({
      query: {
        limit: MAX_TASKS,
        ...(taskType === 'all' ? {} : { task_type: taskType }),
        ...(status === 'all' ? {} : { status }),
      },
    }),
  )
  return normalizeTasks(result).sort(
    (left, right) =>
      Number(right.created_at || 0) - Number(left.created_at || 0),
  )
}
