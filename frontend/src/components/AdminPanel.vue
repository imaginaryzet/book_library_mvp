<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '../api/client'
import type { Role, UserResponse } from '../api/schema'

defineProps<{ currentId?: number }>()
const users = ref<UserResponse[]>([])
const message = ref('')
const error = ref('')

async function load() {
  error.value = ''
  try {
    users.value = await api.listUsers()
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Ошибка загрузки пользователей'
  }
}

async function setRole(user: UserResponse, event: Event) {
  const role = (event.target as HTMLSelectElement).value as Role
  error.value = ''
  message.value = ''
  try {
    const updated = await api.changeRole(user.id, role)
    user.role = updated.role
    message.value = `Роль пользователя ${updated.email} обновлена.`
  } catch (err) {
    ;(event.target as HTMLSelectElement).value = user.role
    error.value = err instanceof Error ? err.message : 'Не удалось изменить роль'
  }
}

async function retryPending() {
  error.value = ''
  message.value = ''
  try {
    const res = await api.retryDeletions()
    message.value = `Удалено отложенных файлов из хранилища: ${res.deleted_files}.`
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Ошибка повтора удаления'
  }
}

onMounted(load)
</script>

<template>
  <section class="panel">
    <div class="panel-head">
      <h2>Управление пользователями и хранилищем</h2>
      <button type="button" class="btn" @click="retryPending">Повторить удаление файлов</button>
    </div>
    <p v-if="message" class="info-text">{{ message }}</p>
    <p v-if="error" class="error-text">{{ error }}</p>

    <table class="data-table">
      <thead>
        <tr>
          <th>ID</th>
          <th>Имя</th>
          <th>Email</th>
          <th>Роль</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="u in users" :key="u.id">
          <td>{{ u.id }}</td>
          <td>{{ u.full_name }}</td>
          <td>{{ u.email }}</td>
          <td>
            <select :disabled="u.id === currentId" :value="u.role" @change="setRole(u, $event)">
              <option value="user">Пользователь</option>
              <option value="admin">Администратор</option>
            </select>
          </td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
