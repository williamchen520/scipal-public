import { createRouter, createWebHistory } from 'vue-router';
import { useSessionStore } from '../stores/session';
import PaperList from '../views/PaperList.vue';
import PaperDetail from '../views/PaperDetail.vue';
import Login from '../views/Login.vue';
import Audit from '../views/Audit.vue';
import TrustCenter from '../views/TrustCenter.vue';
import Search from '../views/Search.vue';
import Qa from '../views/Qa.vue';
import Review from '../views/Review.vue';
import Hitl from '../views/Hitl.vue';
import BioCaseList from '../views/BioCaseList.vue';
import BioCaseCockpit from '../views/BioCaseCockpit.vue';
import BioPlan from '../views/BioPlan.vue';
import BioRun from '../views/BioRun.vue';
import BioReport from '../views/BioReport.vue';
import BioCodeWorkbench from '../views/BioCodeWorkbench.vue';
import BioSites from '../views/BioSites.vue';
import BioPlatform from '../views/BioPlatform.vue';
import BioIncident from '../views/BioIncident.vue';
import NotFound from '../views/NotFound.vue';
import Projects from '../views/Projects.vue';

const router = createRouter({
  history: createWebHistory('/'),
  routes: [
    { path: '/', redirect: '/papers' },
    { path: '/login', component: Login, meta: { public: true } },
    { path: '/papers', component: PaperList },
    { path: '/projects', component: Projects },
    { path: '/search', component: Search },
    { path: '/qa', component: Qa },
    { path: '/reviews', component: Review },
    { path: '/hitl', component: Hitl },
    { path: '/papers/:id', component: PaperDetail },
    { path: '/audit', component: Audit },
    { path: '/trust', component: TrustCenter },
    { path: '/bio/cases', component: BioCaseList },
    { path: '/bio/cases/:case_id', component: BioCaseCockpit },
    { path: '/bio/cases/:case_id/plan', component: BioPlan },
    { path: '/bio/runs/:run_id', component: BioRun },
    { path: '/bio/cases/:case_id/report', component: BioReport },
    { path: '/bio/code', component: BioCodeWorkbench },
    { path: '/bio/sites', component: BioSites },
    { path: '/bio/platform', component: BioPlatform },
    { path: '/bio/incidents/:incident_id', component: BioIncident },
    { path: '/:pathMatch(.*)*', component: NotFound },
  ],
});

router.beforeEach(async (to) => {
  const session = useSessionStore();
  await session.ensure();
  if (!to.meta.public && !session.authenticated) {
    return { path: '/login', query: { next: to.fullPath } };
  }
  if (to.path === '/login' && session.authenticated) {
    return { path: '/papers' };
  }
  return true;
});

export default router;
