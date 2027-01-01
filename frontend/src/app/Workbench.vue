<script setup lang="ts">
import {computed,ref} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {groups,pages,useNavigation} from './navigation'

const route=useRoute()
const router=useRouter()
const nav=useNavigation()
const active=computed(()=>pages.find(p=>p.key===route.name))
const editor=ref<{leave?:()=>boolean}>()
router.beforeEach((to,from)=>to.name===from.name || (editor.value?.leave?.() ?? true))
router.afterEach(()=>{if(window.innerWidth<=850) nav.open=false})
</script>

<template>
  <div class="workspace">
    <div class="mast">
      <button aria-label="切换导航" :aria-expanded="nav.open" @click="nav.open=!nav.open">
        <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M1 3h16M1 9h16M1 15h16" stroke="currentColor" stroke-width="1.6"/></svg>
      </button>
      <strong>ISCP</strong><span>需求计划</span>
      <small>MBG-DEMO　 /　 本地模拟</small>
    </div>
    <nav v-show="nav.open" class="rail" aria-label="模块切换">
      <div v-for="group in groups" :key="group">
        <b>{{ group }}</b>
        <RouterLink v-for="item in pages.filter(p=>p.group===group)" :key="item.key" :to="{name:item.key}">
          {{ item.label }}
        </RouterLink>
      </div>
    </nav>
    <div class="content">
      <div class="crumb">{{ active?.group }}　 /　 <strong>{{ active?.label }}</strong></div>
      <RouterView v-slot="{Component}">
        <main v-if="route.name!=='editor'" :key="route.name?.toString()">
          <component :is="Component" ref="editor" @inspect="router.push('/imports')" />
        </main>
        <component v-else :is="Component" :key="route.path" />
      </RouterView>
    </div>
  </div>
</template>
