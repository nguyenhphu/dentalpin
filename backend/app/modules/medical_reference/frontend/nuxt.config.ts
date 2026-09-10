// Nuxt layer for the `medical_reference` module.
export default defineNuxtConfig({
  i18n: {
    locales: [
      { code: 'en', file: 'en.json' },
      { code: 'es', file: 'es.json' },
      { code: 'fr', file: 'fr.json' },
      { code: 'vi', file: 'vi.json' }
    ],
    langDir: 'locales'
  }
})
