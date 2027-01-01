import {createApp} from 'vue'
import {createPinia} from 'pinia'
import {createRouter, createWebHashHistory} from 'vue-router'
import Workbench from './Workbench.vue'
import {pages} from './navigation'
import './style.css'

if (/^#[a-z]/.test(location.hash)) history.replaceState(null, '', '#/'+location.hash.slice(1))
const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    ...pages.map(({key, component}) => ({
      path: '/'+key, name: key, component,
      alias: key==='editor' ? ['/reviewer','/publisher','/auditor'] : []
    })),
    {path:'/:pathMatch(.*)*',redirect:'/products'}
  ]
})
createApp(Workbench).use(createPinia()).use(router).mount('#app')
