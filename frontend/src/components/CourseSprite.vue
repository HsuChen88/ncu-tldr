<script setup lang="ts">
/**
 * 課程小精靈：抱著小課表、托腮思考，頭上輪流冒出問號。
 * 純 SVG + CSS 動畫，不載入圖片或影片；使用者偏好減少動態時只留一個靜態問號。
 */
withDefaults(defineProps<{ size?: number }>(), { size: 40 })
</script>

<template>
  <span class="sprite" :style="{ '--sprite-size': `${size}px` }" aria-hidden="true">
    <svg class="sprite__body" viewBox="0 0 64 64" width="100%" height="100%">
      <defs>
        <linearGradient id="course-sprite-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#d4efec" />
          <stop offset="1" stop-color="#93cbc7" />
        </linearGradient>
      </defs>

      <!-- 小課表：左手抱著，其中兩格有淺色底 -->
      <g class="sprite__card">
        <rect x="3" y="33" width="15" height="17" rx="2.5" fill="#fff" stroke="#3f6f6c" stroke-width="1.6" />
        <path d="M3 38.5h15M8 38.5V50M13 38.5V50M3 44.2h15" stroke="#3f6f6c" stroke-width="0.9" opacity="0.55" />
        <rect x="8.4" y="38.9" width="4.2" height="4.9" fill="#7fa9b8" opacity="0.45" />
        <rect x="13.4" y="44.6" width="4.2" height="5" fill="#7fa9b8" opacity="0.45" />
      </g>

      <!-- 身體：圓頭加一縷精靈尾巴 -->
      <path
        d="M33 8c13 0 21 9.5 21 21.5S46 50 36.5 51c-5 .5-8 3.6-11 8 .2-5-.6-7.7-3.6-9.8C15 45.6 11.5 38.6 11.5 30 11.5 17.5 20 8 33 8Z"
        fill="url(#course-sprite-fill)"
        stroke="#3f6f6c"
        stroke-width="2"
        stroke-linejoin="round"
      />
      <ellipse cx="23.5" cy="17.5" rx="4" ry="2.4" fill="#fff" opacity="0.7" transform="rotate(-28 23.5 17.5)" />

      <!-- 左手扶著課表 -->
      <path d="M14.5 38c-1.6 1.2-2.4 2.4-2.6 3.8" fill="none" stroke="#3f6f6c" stroke-width="2" stroke-linecap="round" />

      <!-- 思考中的眉毛、往右上飄的眼睛 -->
      <path d="M23 21.5q3.5-2.6 7-.8M36.5 20.2q3.6-1.4 7 .9" fill="none" stroke="#3f6f6c" stroke-width="1.6" stroke-linecap="round" />
      <g class="sprite__eyes">
        <ellipse cx="27" cy="28" rx="2.5" ry="3.3" fill="#2f4f4d" />
        <ellipse cx="39.5" cy="28" rx="2.5" ry="3.3" fill="#2f4f4d" />
        <circle cx="27.9" cy="26.8" r="0.9" fill="#fff" />
        <circle cx="40.4" cy="26.8" r="0.9" fill="#fff" />
      </g>
      <ellipse cx="21.5" cy="34.5" rx="3" ry="1.7" fill="#f2a9a9" opacity="0.65" />
      <ellipse cx="45" cy="34.5" rx="3" ry="1.7" fill="#f2a9a9" opacity="0.65" />
      <path d="M30 38.4q2.2-1.4 4.4.2" fill="none" stroke="#3f6f6c" stroke-width="1.5" stroke-linecap="round" />

      <!-- 右手托腮 -->
      <g class="sprite__hand">
        <path d="M52.5 39c-1.8 3-4.2 4.6-7 4.8" fill="none" stroke="#3f6f6c" stroke-width="2" stroke-linecap="round" />
        <circle cx="44" cy="42.4" r="2.5" fill="#c3e6e3" stroke="#3f6f6c" stroke-width="1.5" />
      </g>

      <path class="sprite__sparkle" d="M9 13l1.2-3 1.2 3 3 1.2-3 1.2-1.2 3-1.2-3-3-1.2Z" fill="#e8c77a" />
    </svg>

    <span class="sprite__mark sprite__mark--1">?</span>
    <span class="sprite__mark sprite__mark--2">?</span>
    <span class="sprite__mark sprite__mark--3">?</span>
  </span>
</template>

<style scoped>
.sprite {
  position: relative;
  display: inline-block;
  flex-shrink: 0;
  width: var(--sprite-size);
  height: var(--sprite-size);
}

.sprite__body {
  display: block;
  overflow: visible;
  animation: sprite-float 2.6s ease-in-out infinite;
}

.sprite__eyes {
  transform-box: fill-box;
  transform-origin: center;
  animation: sprite-ponder 5.2s ease-in-out infinite;
}

.sprite__hand {
  transform-box: view-box;
  transform-origin: 52px 39px;
  animation: sprite-tap 2.6s ease-in-out infinite;
}

.sprite__card {
  transform-box: view-box;
  transform-origin: 10px 50px;
  transform: rotate(-10deg);
}

.sprite__sparkle {
  transform-box: fill-box;
  transform-origin: center;
  animation: sprite-twinkle 2.6s ease-in-out infinite;
}

.sprite__mark {
  position: absolute;
  font-weight: 800;
  line-height: 1;
  color: #4f8e8a;
  text-shadow: 0 1px 0 #fff, 0 0 4px #fff;
  opacity: 0;
  pointer-events: none;
  animation: sprite-mark 3.6s ease-out infinite;
}

.sprite__mark--1 { top: -6%; right: -14%; font-size: calc(var(--sprite-size) * 0.4); }
.sprite__mark--2 { top: -26%; right: 12%; font-size: calc(var(--sprite-size) * 0.3); animation-delay: 1.2s; }
.sprite__mark--3 { top: -14%; right: -36%; font-size: calc(var(--sprite-size) * 0.26); animation-delay: 2.4s; }

@keyframes sprite-float {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-2px); }
}

/* 眼神往右上飄、停一下，再眨眼回來 */
@keyframes sprite-ponder {
  0%, 12% { transform: translate(0, 0) scaleY(1); }
  22%, 60% { transform: translate(1.6px, -1.4px) scaleY(1); }
  64% { transform: translate(1.6px, -1.4px) scaleY(0.12); }
  68%, 80% { transform: translate(1.6px, -1.4px) scaleY(1); }
  90%, 100% { transform: translate(0, 0) scaleY(1); }
}

@keyframes sprite-tap {
  0%, 100% { transform: rotate(0deg); }
  50% { transform: rotate(-6deg); }
}

@keyframes sprite-twinkle {
  0%, 100% { transform: scale(0.6); opacity: 0.4; }
  50% { transform: scale(1.1); opacity: 1; }
}

/* 問號：彈出、往上飄、淡出 */
@keyframes sprite-mark {
  0% { opacity: 0; transform: translateY(4px) scale(0.3) rotate(-12deg); }
  12% { opacity: 1; transform: translateY(0) scale(1.2) rotate(6deg); }
  22% { transform: translateY(-1px) scale(1) rotate(0deg); }
  70% { opacity: 1; transform: translateY(-8px) scale(1) rotate(-4deg); }
  100% { opacity: 0; transform: translateY(-14px) scale(0.9) rotate(4deg); }
}

@media (prefers-reduced-motion: reduce) {
  .sprite__body,
  .sprite__eyes,
  .sprite__hand,
  .sprite__sparkle,
  .sprite__mark {
    animation: none;
  }

  .sprite__mark--1 {
    opacity: 1;
  }
}
</style>
