import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import BookCard from '../components/BookCard.vue'
import type { BookResponse } from '../api/schema'

const activeBook: BookResponse = {
  id: 1,
  title: 'Дюна',
  author: 'Фрэнк Герберт',
  genre: 'Фантастика',
  isbn: '978-5-17-090123-4',
  year: 1965,
  description: null,
  status: 'active',
  original_filename: 'dune.epub',
  content_type: 'application/epub+zip',
  in_shelf: false
}

describe('BookCard', () => {
  it('renders active book and emits download event', async () => {
    const wrapper = mount(BookCard, {
      props: { book: activeBook, mode: 'catalog', role: 'guest' }
    })
    expect(wrapper.text()).toContain('Дюна')
    expect(wrapper.text()).toContain('Фрэнк Герберт')
    expect(wrapper.text()).not.toContain('Удалена')
    await wrapper.get('[data-test="download-btn"]').trigger('click')
    expect(wrapper.emitted('download')?.[0]?.[0]).toEqual(activeBook)
  })

  it('shows deleted badge on personal shelf', () => {
    const deletedBook: BookResponse = { ...activeBook, status: 'deleted', in_shelf: true }
    const wrapper = mount(BookCard, {
      props: { book: deletedBook, mode: 'shelf', role: 'user' }
    })
    expect(wrapper.classes()).toContain('is-deleted')
    expect(wrapper.text()).toContain('Удалена')
    expect(wrapper.text()).toContain('Убрать с полки')
  })
})

it('disables download of deleted files', () => {
  const wrapper = mount(BookCard, {
    props: { book: { ...activeBook, status: 'deleted' }, mode: 'shelf', role: 'user' }
  })
  expect(wrapper.get('[data-test="download-btn"]').attributes('disabled')).toBeDefined()
  expect(wrapper.text()).toContain('Книга удалена из каталога')
})

it('only administrators can open history', async () => {
  const wrapper = mount(BookCard, {
    props: { book: activeBook, mode: 'catalog', role: 'user' }
  })
  expect(wrapper.text()).not.toContain('История')
  await wrapper.setProps({ role: 'admin' })
  await wrapper.findAll('button').find(button => button.text() === 'История')!.trigger('click')
  expect(wrapper.emitted('history')?.[0]?.[0]).toEqual(activeBook)
})
