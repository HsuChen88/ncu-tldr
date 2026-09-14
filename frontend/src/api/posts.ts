import { request } from './client'

export interface Post {
  id: number
  board: string
  title: string
  content: string
  author: string
  is_demo: boolean
  created_at: string
}

export interface PostDraft {
  board: string
  title: string
  content: string
}

export const getBoards = () => request<string[]>('/api/v1/posts/boards')
export function getPosts(board = '', offset = 0, limit = 20, keyword = '') {
  const query = new URLSearchParams({ offset: String(offset), limit: String(limit) })
  if (board)
    query.set('board', board)
  if (keyword)
    query.set('q', keyword)
  return request<Post[]>(`/api/v1/posts?${query}`)
}
export const getPost = (id: string) => request<Post>(`/api/v1/posts/${encodeURIComponent(id)}`)
export const createPost = (draft: PostDraft) => request<Post>('/api/v1/posts', { method: 'POST', body: JSON.stringify(draft) })
