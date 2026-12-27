<script setup lang="ts">
import type { CourseComment } from '@/types'
import { computed, ref } from 'vue'
import { reactToReview } from '@/api/likes'
import { useLoginPromptStore } from '@/stores/useLoginPromptStore'
import StarRating from './StarRating.vue'

const props = withDefaults(defineProps<{
  review: CourseComment
  courseId?: number
  showDelete?: boolean
  canReact?: boolean
}>(), { canReact: true })

const emit = defineEmits<{
  delete: [{ reviewId: number }]
}>()

interface VoteState {
  likes: number
  dislikes: number
  userReaction: 'like' | 'dislike' | null
}

const localVote = ref<VoteState>({
  likes: props.review.likes,
  dislikes: props.review.dislikes,
  userReaction: props.review.userReaction ?? null,
})
const loginPrompt = useLoginPromptStore()

async function reactReview(reaction: 'like' | 'dislike') {
  if (props.courseId === undefined)
    return
  if (!props.canReact) {
    loginPrompt.open()
    return
  }
  const current = { ...localVote.value }
  const optimistic: VoteState = { ...current }

  if (current.userReaction === reaction) {
    if (reaction === 'like')
      optimistic.likes = Math.max(0, optimistic.likes - 1)
    else
      optimistic.dislikes = Math.max(0, optimistic.dislikes - 1)
    optimistic.userReaction = null
  }
  else {
    if (current.userReaction === 'like')
      optimistic.likes = Math.max(0, optimistic.likes - 1)
    else if (current.userReaction === 'dislike')
      optimistic.dislikes = Math.max(0, optimistic.dislikes - 1)
    if (reaction === 'like')
      optimistic.likes += 1
    else
      optimistic.dislikes += 1
    optimistic.userReaction = reaction
  }

  localVote.value = optimistic

  try {
    const result = await reactToReview(props.courseId, props.review.id, reaction)
    localVote.value = { ...result, userReaction: result.userReaction }
  }
  catch {
    localVote.value = current
  }
}

const ratingEntries = computed<{ label: string, value: number }[]>(() => {
  const r = props.review.ratings
  if (!r)
    return []
  // null = 未評分，不顯示；其餘照原本規則略過 0 分。
  return [
    { label: '收穫', value: r.gain },
    { label: '分數', value: r.highScore },
    { label: '輕鬆', value: r.easiness },
    { label: '風格', value: r.teacherStyle },
  ].filter((e): e is { label: string, value: number } => e.value !== null && e.value > 0)
})

const extraEntries = computed(() => {
  const items: { icon: string, text: string }[] = []
  if (props.review.weeklyHours)
    items.push({ icon: '🕐', text: `每週 ${props.review.weeklyHours} 小時` })
  if (props.review.textbook)
    items.push({ icon: '📕', text: props.review.textbook })
  return items
})

const expanded = ref(false)
const folded = computed(() => props.review.isCollapsed === true && !expanded.value)

const formattedDate = computed(() => {
  const d = new Date(props.review.date)
  if (Number.isNaN(d.getTime()))
    return props.review.date
  const yyyy = d.getFullYear()
  const mm = String(d.getMonth() + 1).padStart(2, '0')
  const dd = String(d.getDate()).padStart(2, '0')
  return `${yyyy}/${mm}/${dd}`
})
</script>

<template>
  <article class="rc" :class="{ 'rc--collapsed': review.isCollapsed }">
    <div class="rc__header">
      <h4 class="rc__title">
        {{ review.title }}
      </h4>
      <span class="rc__date">{{ formattedDate }}</span>
    </div>
    <div v-if="review.isCollapsed" class="rc__collapsed-notice">
      <span>此評價可能與課程無關或含廣告，已收合，評分不計入課程總評。</span>
      <button
        type="button"
        class="rc__expand-btn"
        :aria-expanded="expanded"
        @click="expanded = !expanded"
      >
        {{ expanded ? '收起' : '展開' }}
      </button>
    </div>
    <template v-if="!folded">
      <div v-if="ratingEntries.length" class="rc__ratings">
        <div
          v-for="entry in ratingEntries"
          :key="entry.label"
          class="rc__rating-badge"
        >
          <StarRating :rating="entry.value" :label="entry.label" size="sm" />
          <span>{{ entry.value }}</span>
        </div>
      </div>
      <div v-if="extraEntries.length" class="rc__extras">
        <span
          v-for="entry in extraEntries"
          :key="entry.text"
          class="rc__extra-badge"
        >
          {{ entry.icon }} {{ entry.text }}
        </span>
      </div>
      <p v-if="review.content" class="rc__content">
        {{ review.content }}
      </p>
    </template>
    <div class="rc__footer">
      <div class="rc__votes">
        <template v-if="courseId !== undefined">
          <button
            type="button"
            class="rc__vote-btn"
            :class="{ 'rc__vote-btn--active': localVote.userReaction === 'like' }"
            aria-label="按讚"
            @click="reactReview('like')"
          >
            👍 <span v-if="localVote.likes">{{ localVote.likes }}</span>
          </button>
          <button
            type="button"
            class="rc__vote-btn"
            :class="{ 'rc__vote-btn--active': localVote.userReaction === 'dislike' }"
            aria-label="倒讚"
            @click="reactReview('dislike')"
          >
            👎 <span v-if="localVote.dislikes">{{ localVote.dislikes }}</span>
          </button>
        </template>
        <!-- 沒有 courseId 就無從送出反應（如「我的評價」），改為唯讀顯示票數 -->
        <template v-else>
          <span class="rc__vote-count" aria-label="按讚數">👍 {{ review.likes }}</span>
          <span class="rc__vote-count" aria-label="倒讚數">👎 {{ review.dislikes }}</span>
        </template>
      </div>
      <button
        v-if="showDelete"
        type="button"
        class="rc__delete-btn"
        @click="emit('delete', { reviewId: review.id })"
      >
        刪除評價
      </button>
    </div>
  </article>
</template>

<style scoped>
.rc {
  background: var(--color-surface);
  border-radius: var(--radius-lg);
  padding: var(--spacing-lg);
  box-shadow: var(--shadow-sm);
  border: 1px solid rgba(0, 0, 0, 0.04);
}

.rc--collapsed {
  background: var(--color-background-alt);
  box-shadow: none;
  border-style: dashed;
  border-color: rgba(0, 0, 0, 0.12);
}

.rc__collapsed-notice {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--spacing-sm);
  margin-bottom: var(--spacing-sm);
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.rc__expand-btn {
  flex-shrink: 0;
  padding: 2px 10px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-accent-primary);
  color: var(--color-accent-primary);
  background: transparent;
  font-size: var(--font-size-xs);
  transition: all var(--transition-fast);
}

.rc__expand-btn:hover {
  background: var(--color-accent-primary);
  color: white;
}

.rc__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--spacing-sm);
  margin-bottom: var(--spacing-sm);
}

.rc__title {
  font-weight: 700;
  font-size: var(--font-size-base);
  color: var(--color-text-primary);
  flex: 1;
}

.rc__date {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.rc__ratings {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-xs);
  margin-bottom: var(--spacing-sm);
}

.rc__rating-badge {
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-xs);
  padding: 2px 8px;
  border-radius: var(--radius-full);
  background: rgba(212, 165, 116, 0.12);
  color: var(--color-star-filled);
  font-size: var(--font-size-xs);
  font-weight: 500;
}

.rc__extras {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-xs);
  margin-bottom: var(--spacing-sm);
}

.rc__extra-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: var(--radius-full);
  background: var(--color-tag-bg);
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
}

.rc__content {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: 1.65;
  margin-bottom: var(--spacing-sm);
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.rc__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--spacing-sm);
  margin-top: var(--spacing-sm);
}

.rc__votes {
  display: flex;
  gap: var(--spacing-xs);
}

.rc__vote-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: var(--radius-full);
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  background: var(--color-tag-bg);
  transition: all var(--transition-fast);
}

.rc__vote-count {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: var(--radius-full);
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  background: var(--color-tag-bg);
}

.rc__vote-btn:hover {
  background: rgba(127, 169, 184, 0.12);
  color: var(--color-accent-primary);
}

.rc__vote-btn--active {
  background: var(--color-accent-primary);
  color: white;
}

.rc__delete-btn {
  padding: 4px 12px;
  border-radius: var(--radius-sm);
  background: var(--color-tag-bg);
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  transition: var(--transition-fast);
}

.rc__delete-btn:hover {
  background: #ffe8e8;
  color: #b02222;
}
</style>
