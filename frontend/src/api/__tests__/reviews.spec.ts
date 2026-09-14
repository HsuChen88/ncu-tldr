import { afterEach, describe, expect, it, vi } from 'vitest'
import { createReview, getMyReviews, getReviews } from '@/api/reviews'

function jsonResponse(body: unknown) {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  })
}

const baseRaw = {
  id: 1,
  user: '匿名',
  title: '[114-1] 資料結構',
  content: '只評了一項',
  date: '2026-09-01',
  likes: 0,
  dislikes: 0,
  parentId: null,
  semester: '114-1',
  weeklyHours: null,
  textbook: null,
}

describe('reviews api', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('keeps unrated fields as null instead of collapsing them to 0', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse([
      { ...baseRaw, ratings: { gain: 5, highScore: null, easiness: null, teacherStyle: null } },
    ])))

    const [review] = await getReviews(1)
    expect(review.ratings).toEqual({
      gain: 5,
      highScore: null,
      easiness: null,
      teacherStyle: null,
    })
  })

  it('treats a missing rating field as unrated rather than 0', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse([
      { ...baseRaw, ratings: { gain: 4 } },
    ])))

    const [review] = await getReviews(1)
    expect(review.ratings).toEqual({
      gain: 4,
      highScore: null,
      easiness: null,
      teacherStyle: null,
    })
  })

  it('reports a review with no ratings at all as undefined', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse([
      { ...baseRaw, ratings: null },
    ])))

    const [review] = await getReviews(1)
    expect(review.ratings).toBeUndefined()
  })

  it('keeps the semester so the panel can sort by it', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse([
      { ...baseRaw, ratings: null },
      { ...baseRaw, id: 2, semester: null, ratings: null },
    ])))

    const [withSemester, withoutSemester] = await getReviews(1)
    expect(withSemester?.semester).toBe('114-1')
    expect(withoutSemester?.semester).toBeNull()
  })

  it('keeps the course identity of my own reviews so they can be filtered by course', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse([
      { ...baseRaw, ratings: null, courseId: 7, courseName: '資料結構' },
    ])))

    const [review] = await getMyReviews()
    expect(review.courseId).toBe(7)
    expect(review.courseName).toBe('資料結構')
  })

  it('sends unrated fields to the API as null', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({
      ...baseRaw,
      ratings: { gain: 5, highScore: null, easiness: null, teacherStyle: null },
    }))
    vi.stubGlobal('fetch', fetchMock)

    await createReview(1, {
      semester: '114-1',
      content: '只評了一項',
      ratings: { gain: 5, highScore: null, easiness: null, teacherStyle: null },
      weeklyHours: null,
      textbook: null,
    })

    const body = JSON.parse(fetchMock.mock.calls[0][1].body)
    expect(body).not.toHaveProperty('title')
    expect(body.ratings).toEqual({
      gain: 5,
      highScore: null,
      easiness: null,
      teacherStyle: null,
    })
  })
})
