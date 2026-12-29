import { defineConfig } from 'vite';
export default defineConfig({server:{proxy:{'/api':'http://localhost:8000','/ahoum-images':'http://localhost:9000'}},test:{environment:'jsdom',setupFiles:['./src/test-setup.js']}});
