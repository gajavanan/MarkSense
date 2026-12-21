<script>
  import { currentUser } from '$lib/stores/auth';
  import LoginPage from '$lib/components/LoginPage.svelte';
  import AdminPortal from '$lib/components/AdminPortal.svelte';
  import TeacherPortal from '$lib/components/TeacherPortal.svelte';
  import StudentPortal from '$lib/components/StudentPortal.svelte';
</script>

<svelte:head>
  <title>MarkSense — Board-Pattern Assessment &amp; Weak-Topic Learning Analytics</title>
</svelte:head>

{#if !$currentUser}
  <LoginPage />
{:else if $currentUser.role === 'ADMIN'}
  <AdminPortal />
{:else if $currentUser.role === 'TEACHER'}
  <TeacherPortal />
{:else}
  <StudentPortal />
{/if}
