<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, getStoredToken, setStoredToken } from './api/client'
import type { BookResponse, Role, TokenResponse, UserResponse } from './api/schema'
import HistoryModal from './components/HistoryModal.vue'
import AdminPanel from './components/AdminPanel.vue'
import AuthModal from './components/AuthModal.vue'
import BookCard from './components/BookCard.vue'
import EditBookModal from './components/EditBookModal.vue'
import UploadModal from './components/UploadModal.vue'

const user = ref<UserResponse | null>(null)
const activeTab = ref<'catalog' | 'shelf' | 'admin'>('catalog')
const books = ref<BookResponse[]>([])
const shelfBooks = ref<BookResponse[]>([])
const genres = ref<string[]>([])

const searchQuery = ref('')
const selectedGenre = ref('')
const filterYear = ref('')

const showAuth = ref(false)
const showUpload = ref(false)
const historyBook = ref<BookResponse | null>(null)
const editingBook = ref<BookResponse | null>(null)
const notice = ref('')
const error = ref('')

const role = computed<Role>(() => user.value?.role ?? 'guest')

function showNotice(text: string) {
  notice.value = text
  error.value = ''
  window.setTimeout(() => {
    if (notice.value === text) notice.value = ''
  }, 4000)
}

async function loadCatalog() {
  try {
    const [items, genreList] = await Promise.all([
      api.searchBooks({ q: searchQuery.value, genre: selectedGenre.value, year: filterYear.value }),
      api.listGenres()
    ])
    books.value = items
    genres.value = genreList
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Ошибка загрузки каталога'
  }
}

async function loadShelf() {
  if (!user.value) return
  try {
    shelfBooks.value = await api.getShelf()
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Ошибка загрузки полки'
  }
}

function resetFilters() {
  searchQuery.value = ''
  selectedGenre.value = ''
  filterYear.value = ''
  loadCatalog()
}

function handleAuthenticated(payload: TokenResponse) {
  setStoredToken(payload.access_token)
  user.value = payload.user
  showAuth.value = false
  loadCatalog()
  loadShelf()
  showNotice(`Вы вошли как ${payload.user.full_name}.`)
}

function logout() {
  setStoredToken(null)
  user.value = null
  shelfBooks.value = []
  activeTab.value = 'catalog'
  loadCatalog()
}

async function handleDownload(book: BookResponse) {
  if (book.status === 'deleted') {
    error.value = 'Книга удалена из каталога'
    return
  }
  try {
    const resp = await fetch(api.downloadUrl(book.id))
    if (!resp.ok) {
      const data = await resp.json().catch(() => null)
      error.value = data?.detail || 'Не удалось скачать файл'
      return
    }
    const blob = await resp.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = book.original_filename || `book-${book.id}`
    a.click()
    URL.revokeObjectURL(url)
  } catch {
    error.value = 'Ошибка сети при скачивании книги'
  }
}

async function addToShelf(book: BookResponse) {
  try {
    await api.addToShelf(book.id)
    showNotice(`«${book.title}» добавлена на личную полку.`)
    await Promise.all([loadCatalog(), loadShelf()])
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Ошибка добавления на полку'
  }
}

async function removeFromShelf(book: BookResponse) {
  try {
    await api.removeFromShelf(book.id)
    showNotice(`«${book.title}» убрана с личной полки.`)
    await Promise.all([loadCatalog(), loadShelf()])
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Ошибка удаления с полки'
  }
}

async function deleteFromCatalog(book: BookResponse) {
  if (!window.confirm(`Удалить «${book.title}» из каталога? Файл станет недоступен всем читателям.`)) return
  try {
    const res = await api.deleteBook(book.id)
    showNotice(
      res.file_removed_from_storage
        ? `«${book.title}» удалена из общего каталога.`
        : `«${book.title}» помечена как удаленная; очистка файла отложена.`
    )
    await Promise.all([loadCatalog(), loadShelf()])
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Ошибка удаления книги'
  }
}

onMounted(async () => {
  if (getStoredToken()) {
    try {
      user.value = await api.me()
    } catch {
      setStoredToken(null)
    }
  }
  await loadCatalog()
  if (user.value) await loadShelf()
})
</script>

<template>
  <div class="layout">
    <header class="topbar">
      <div class="brand">
        <strong>Электронная библиотека</strong>
        <span class="subtitle">MVP</span>
      </div>

      <nav class="nav">
        <button :class="{ active: activeTab === 'catalog' }" @click="activeTab = 'catalog'; loadCatalog()">
          Каталог
        </button>
        <button
          v-if="user"
          :class="{ active: activeTab === 'shelf' }"
          @click="activeTab = 'shelf'; loadShelf()"
        >
          Моя полка
        </button>
        <button
          v-if="role === 'admin'"
          :class="{ active: activeTab === 'admin' }"
          @click="activeTab = 'admin'"
        >
          Администрирование
        </button>
      </nav>

      <div class="auth-area">
        <button v-if="user" type="button" class="btn btn-primary" @click="showUpload = true">
          Загрузить книгу
        </button>
        <template v-if="user">
          <span class="user-label">{{ user.full_name }} ({{ user.role }})</span>
          <button type="button" class="btn" @click="logout">Выйти</button>
        </template>
        <button v-else type="button" class="btn" @click="showAuth = true">Войти</button>
      </div>
    </header>

    <main class="container">
      <p v-if="notice" class="banner banner-info">{{ notice }}</p>
      <p v-if="error" class="banner banner-error">{{ error }}</p>

      <section v-if="activeTab === 'catalog'">
        <form class="filter-bar" @submit.prevent="loadCatalog">
          <input
            v-model="searchQuery"
            type="search"
            placeholder="Название, автор или ISBN"
          />
          <select v-model="selectedGenre" @change="loadCatalog">
            <option value="">Все жанры</option>
            <option v-for="g in genres" :key="g" :value="g">{{ g }}</option>
          </select>
          <input
            v-model="filterYear"
            type="number"
            min="1000"
            max="2100"
            placeholder="Год"
            class="year-input"
          />
          <button type="submit" class="btn btn-primary">Найти</button>
          <button type="button" class="btn" @click="resetFilters">Сбросить</button>
        </form>

        <div v-if="books.length" class="cards-grid">
          <BookCard
            v-for="book in books"
            :key="book.id"
            :book="book"
            mode="catalog"
            :role="role"
            @download="handleDownload"
            @add-shelf="addToShelf"
            @remove-shelf="removeFromShelf"
            @edit="editingBook = $event"
            @history="historyBook = $event"
            @delete-catalog="deleteFromCatalog"
          />
        </div>
        <p v-else class="empty-state">Книги по заданным условиям не найдены.</p>
      </section>

      <section v-else-if="activeTab === 'shelf'">
        <h2 class="section-title">Личная полка</h2>
        <div v-if="shelfBooks.length" class="cards-grid">
          <BookCard
            v-for="book in shelfBooks"
            :key="book.id"
            :book="book"
            mode="shelf"
            :role="role"
            @download="handleDownload"
            @remove-shelf="removeFromShelf"
            @edit="editingBook = $event"
            @history="historyBook = $event"
            @delete-catalog="deleteFromCatalog"
          />
        </div>
        <p v-else class="empty-state">На вашей полке пока нет книг.</p>
      </section>

      <AdminPanel :current-id="user?.id" v-else-if="activeTab === 'admin' && role === 'admin'" />
    </main>

    <AuthModal v-if="showAuth" @close="showAuth = false" @authenticated="handleAuthenticated" />
    <UploadModal
      v-if="showUpload"
      @close="showUpload = false"
      @uploaded="showUpload = false; loadCatalog(); loadShelf(); showNotice('Книга загружена.')"
      @picked-existing="showUpload = false; loadCatalog(); loadShelf(); showNotice('Существующая книга добавлена на полку.')"
    />
    <HistoryModal v-if="historyBook" :book="historyBook" @close="historyBook = null" />
    <EditBookModal
      v-if="editingBook"
      :book="editingBook"
      @close="editingBook = null"
      @saved="editingBook = null; loadCatalog(); loadShelf(); showNotice('Карточка обновлена.')"
    />
  </div>
</template>
