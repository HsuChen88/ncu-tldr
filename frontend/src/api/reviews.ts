import type { CourseComment, CourseRatings } from '@/types'
import { request } from './client'

export type ReviewRatingsInput = {
  [Key in keyof CourseRatings]: CourseRatings[Key] | null
}

interface RawReview {
  id: number
  courseId?: number
  user: string
  title: string
  content: string | null
  date: string
  likes: number
  dislikes: number
  parentId: number | null
  isDeleted?: boolean
  canDelete?: boolean
  ratings: ReviewRatingsInput | null
  semester: string | null
  weeklyHours: number | null
  textbook: string | null
}

function normalizeRatings(ratings: ReviewRatingsInput | null): CourseRatings | undefined {
  if (!ratings)
    return undefined

  return {
    gain: ratings.gain ?? 0,
    highScore: ratings.highScore ?? 0,
    easiness: ratings.easiness ?? 0,
    teacherStyle: ratings.teacherStyle ?? 0,
  }
}

function normalizeReview(raw: RawReview): CourseComment {
  return {
    id: raw.id,
    courseId: raw.courseId,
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
  }
}

export interface SubmitReviewInput {
  semester: string
  title: string
  content: string | null
  ratings: ReviewRatingsInput | null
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
      title: payload.title,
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
