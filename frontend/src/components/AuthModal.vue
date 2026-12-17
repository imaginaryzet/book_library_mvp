<script setup lang="ts">
import { ref } from 'vue'
import { api } from '../api/client'
import type { TokenResponse } from '../api/schema'

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'authenticated', payload: TokenResponse): void
}>()

const tab = ref<'login' | 'register'>('login')
const email = ref('')
const fullName = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)

async function submit() {
  error.value = ''
  loading.value = true
  try {
    const res =
      tab.value === 'login'
        ? await api.login(email.value, password.value)
        : await api.register(email.value, fullName.value, password.value)
    emit('authenticated', res)
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Не удалось выполнить запрос'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="modal-backdrop" @click.self="emit('close')">
    <div class="modal">
      <div class="modal-tabs">
        <button :class="{ active: tab === 'login' }" @click="tab = 'login'">Вход</button>
        <button :class="{ active: tab === 'register' }" @click="tab = 'register'">Регистрация</button>
      </div>

      <form class="stack" @submit.prevent="submit">
        <label v-if="tab === 'register'">
          Имя
          <input v-model="fullName" type="text" required minlength="2" placeholder="Иван Иванов" />
        </label>
        <label>
          Email
          <input v-model="email" type="email" required placeholder="reader@library.local" />
        </label>
        <label>
          Пароль
          <input v-model="password" type="password" required minlength="8" placeholder="Минимум 8 символов" />
        </label>

        <p v-if="error" class="error-text">{{ error }}</p>

        <div class="modal-actions">
          <button type="button" class="btn" @click="emit('close')">Отмена</button>
          <button type="submit" class="btn btn-primary" :disabled="loading">
            {{ tab === 'login' ? 'Войти' : 'Создать аккаунт' }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>
