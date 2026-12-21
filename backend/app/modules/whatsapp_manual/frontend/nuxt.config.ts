export default defineNuxtConfig({
  i18n: {
    locales: [
      { code: 'en', file: 'whatsapp-manual-en.json' },
      { code: 'es', file: 'whatsapp-manual-es.json' },
      { code: 'vi', file: 'whatsapp-manual-vi.json' }
    ],
    langDir: 'locales'
  }
})
