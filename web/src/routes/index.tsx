import { createFileRoute } from '@tanstack/react-router';
import { Dashboard } from '@/components/dashboard';
export const Route = createFileRoute('/')({
  head: () => ({ meta: [{ title: 'Agent Trust Network — Mission Control' }, { name: 'description', content: 'Monitor autonomous agents, verified work, and a cryptographically signed audit trail.' }, { property: 'og:title', content: 'Agent Trust Network' }, { property: 'og:description', content: 'A mission control for trusted autonomous collaboration.' }, { property: 'og:type', content: 'website' }, { name: 'twitter:card', content: 'summary_large_image' }] }),
  component: Dashboard,
});
