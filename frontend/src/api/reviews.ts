import type { CourseComment, ReviewRatings } from '@/types'
import { request } from './client'

interface RawReview {
  id: number
  courseId?: number
  courseName?: string
  user: string
  title: string
  content: string | null
  date: string
  likes: number
  dislikes: number
  parentId: number | null
  isDeleted?: boolean
  canDelete?: boolean
  ratings: ReviewRatings | null
  semester: string | null
  weeklyHours: number | null
  textbook: string | null
  isCollapsed?: boolean
}

/**
 * 後端逐項可回 null（未評分），一律保留 null，不可折成 0。
 * 缺欄位視同未評分。整個 ratings 為 null 時回 undefined，代表這則評價沒有評分。
 */
function normalizeRatings(ratings: ReviewRatings | null): ReviewRatings | undefined {
  if (!ratings)
    return undefined

  return {
    gain: ratings.gain ?? null,
    highScore: ratings.highScore ?? null,
    easiness: ratings.easiness ?? null,
    teacherStyle: ratings.teacherStyle ?? null,
  }
}

function normalizeReview(raw: RawReview): CourseComment {
  return {
    id: raw.id,
    courseId: raw.courseId,
    courseName: raw.courseName,
    user: raw.user,
    title: raw.title,
    content: raw.content ?? '',
    date: raw.date,
    likes: raw.likes,
    dislikes: raw.dislikes,
    parentId: raw.parentId ?? undefined,
    isDeleted: raw.isDeleted ?? false,
    canDelete: raw.canDelete ?? false,
    ratings: normalizeRatings(raw.ratings),
    weeklyHours: raw.weeklyHours,
    textbook: raw.textbook,
    semester: raw.semester,
    isCollapsed: raw.isCollapsed ?? false,
  }
}

export interface SubmitReviewInput {
  semester: string
  content: string | null
  ratings: ReviewRatings | null
  weeklyHours: number | null
  textbook: string | null
}

export async function getReviews(courseId: number): Promise<CourseComment[]> {
  const raw = await request<RawReview[]>(`/api/v1/courses/${courseId}/reviews`)
  return raw.map(normalizeReview)
}

export async function getMyReviews(): Promise<CourseComment[]> {
  const raw = await request<RawReview[]>('/api/v1/auth/me/reviews')
  return raw.map(normalizeReview)
}

export async function createReview(
  courseId: number,
  payload: SubmitReviewInput,
): Promise<CourseComment> {
  const raw = await request<RawReview>(`/api/v1/courses/${courseId}/reviews`, {
    method: 'POST',
    body: JSON.stringify({
      semester: payload.semester,
      content: payload.content,
      ratings: payload.ratings,
      weeklyHours: payload.weeklyHours,
      textbook: payload.textbook,
    }),
  })
  return normalizeReview(raw)
}

export async function deleteReview(
  courseId: number,
  reviewId: number,
): Promise<void> {
  await request<void>(`/api/v1/courses/${courseId}/reviews/${reviewId}`, {
    method: 'DELETE',
  })
}
