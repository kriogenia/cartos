<script lang="ts">
  import FundsPage from './lib/FundsPage.svelte';
  import LoansPage from './lib/LoansPage.svelte';
  import MortgagePage from './lib/MortgagePage.svelte';
  import OverviewPage from './lib/OverviewPage.svelte';
  import PlanPage from './lib/PlanPage.svelte';
  import ProjectionsPage from './lib/ProjectionsPage.svelte';
  import TreasuryPage from './lib/TreasuryPage.svelte';

  const pages = [
    { hash: '#/overview', label: 'Overview' },
    { hash: '#/funds', label: 'Funds' },
    { hash: '#/treasury', label: 'Treasury' },
    { hash: '#/projections', label: 'Projections' },
    { hash: '#/loans', label: 'Loans' },
    { hash: '#/mortgage', label: 'Mortgage bonus' },
    { hash: '#/plan', label: 'Plan' },
  ];

  let current = $state(pages.find((p) => p.hash === location.hash)?.hash ?? pages[0].hash);

  $effect(() => {
    const onChange = () => {
      current = pages.find((p) => p.hash === location.hash)?.hash ?? pages[0].hash;
    };
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  });
</script>

<header class="app-header">
  <h1>Cartos</h1>
  <nav aria-label="Main">
    {#each pages as p (p.hash)}
      <a href={p.hash} aria-current={current === p.hash ? 'page' : undefined}>{p.label}</a>
    {/each}
  </nav>
</header>
<main>
  {#if current === '#/funds'}
    <FundsPage />
  {:else if current === '#/treasury'}
    <TreasuryPage />
  {:else if current === '#/projections'}
    <ProjectionsPage />
  {:else if current === '#/loans'}
    <LoansPage />
  {:else if current === '#/mortgage'}
    <MortgagePage />
  {:else if current === '#/plan'}
    <PlanPage />
  {:else}
    <OverviewPage />
  {/if}
</main>
