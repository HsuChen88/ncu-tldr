import type { CommentTreeNode, CourseComment } from '@/types'

function countDescendants(id: number, byParent: Map<number, CourseComment[]>): number {
  const children = byParent.get(id) ?? []
  return children.reduce((sum, c) => sum + 1 + countDescendants(c.id, byParent), 0)
}

function buildNode(
  comment: CourseComment,
  byParent: Map<number, CourseComment[]>,
  depth: number,
  rootId: number,
  sortFn: (a: CourseComment, b: CourseComment) => number,
): CommentTreeNode {
  const children = (byParent.get(comment.id) ?? []).toSorted(sortFn).map(c => buildNode(c, byParent, depth + 1, rootId, sortFn))
  return { comment, depth, rootId, children }
}

export function buildCommentTree(
  flat: CourseComment[],
  rootSortFn: (a: CourseComment, b: CourseComment, replyCount: Map<number, number>) => number,
  childSortFn: (a: CourseComment, b: CourseComment) => number,
): CommentTreeNode[] {
  const roots = flat.filter(c => c.parentId == null)
  const byParent = new Map<number, CourseComment[]>()
  for (const c of flat) {
    if (c.parentId != null) {
      const list = byParent.get(c.parentId) ?? []
      list.push(c)
      byParent.set(c.parentId, list)
    }
  }
  const replyCount = new Map<number, number>()
  for (const root of roots)
    replyCount.set(root.id, countDescendants(root.id, byParent))
  return roots.toSorted((a, b) => rootSortFn(a, b, replyCount))
    .map(root => buildNode(root, byParent, 0, root.id, childSortFn))
}

export function flattenDescendants(node: CommentTreeNode): CommentTreeNode[] {
  const result: CommentTreeNode[] = []
  for (const child of node.children) {
    result.push(child)
    result.push(...flattenDescendants(child))
  }
  return result
}
