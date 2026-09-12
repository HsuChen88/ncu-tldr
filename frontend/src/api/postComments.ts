import type { CreateCommentPayload, RawComment } from '@/api/comments'
import type { ReactionResult, ReactionType } from '@/api/likes'
import type { CourseComment } from '@/types'
import { request } from '@/api/client'
import { normalizeComment } from '@/api/comments'

const base = (postId: number) => `/api/v1/posts/${postId}/comments`

export async function getPostComments(postId: number): Promise<CourseComment[]> {
  return (await request<RawComment[]>(base(postId))).map(normalizeComment)
}

export async function createPostComment(postId: number, payload: CreateCommentPayload): Promise<CourseComment> {
  const raw = await request<RawComment>(base(postId), { method: 'POST', body: JSON.stringify(payload) })
  return normalizeComment(raw)
}

export async function deletePostComment(postId: number, commentId: number): Promise<void> {
  await request<void>(`${base(postId)}/${commentId}`, { method: 'DELETE' })
}

export async function reactToPostComment(postId: number, commentId: number, reaction: ReactionType): Promise<ReactionResult> {
  const raw = await request<{ likes: number, dislikes: number, user_reaction: 'like' | 'dislike' | null }>(`${base(postId)}/${commentId}/react`, {
    method: 'POST',
    body: JSON.stringify({ reaction }),
  })
  return { likes: raw.likes, dislikes: raw.dislikes, userReaction: raw.user_reaction }
}
