<script>
  import { login } from '$lib/stores/auth';
  import {
    GraduationCap,
    Eye,
    EyeOff,
    Lock,
    User,
    AlertCircle
  } from 'lucide-svelte';

  let loginId = $state('');
  let password = $state('');
  let showPassword = $state(false);
  let errorMsg = $state('');
  let isSubmitting = $state(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (isSubmitting) return;
    errorMsg = '';
    isSubmitting = true;
    try {
      const res = await login(loginId, password);
      if (!res.ok) {
        errorMsg = res.error;
      }
    } finally {
      isSubmitting = false;
    }
  }
</script>

<div class="min-h-[80vh] flex items-center justify-center py-8 px-4">
  <div class="w-full max-w-md space-y-5">
    <!-- Branded Sign-In Card -->
    <div class="bg-white rounded-2xl border border-slate-200 shadow-lg overflow-hidden">
      <div class="bg-slate-900 px-6 py-6 text-white text-center">
        <div class="h-12 w-12 rounded-xl bg-purple-600 flex items-center justify-center mx-auto mb-3 shadow-inner">
          <GraduationCap class="w-7 h-7 text-white" />
        </div>
        <h1 class="text-xl font-bold tracking-tight">MarkSense</h1>
        <p class="text-xs text-slate-300 mt-1">
          CBSE Class 10 &bull; Mathematics &amp; Science Tuition Centre
        </p>
      </div>

      <form onsubmit={handleSubmit} class="p-6 space-y-4">
        {#if errorMsg}
          <div class="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs font-medium flex items-center gap-2">
            <AlertCircle class="w-4 h-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        {/if}

        <div>
          <label class="block text-xs font-semibold text-slate-700 mb-1.5" for="login-id">
            Login ID
          </label>
          <div class="relative">
            <User class="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              id="login-id"
              type="text"
              bind:value={loginId}
              placeholder="e.g. Gaja200627, Meer198814, or Aara201101"
              class="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2.5 text-sm focus:outline-none focus:border-purple-500"
              autocomplete="username"
            />
          </div>
        </div>

        <div>
          <label class="block text-xs font-semibold text-slate-700 mb-1.5" for="login-pass">
            Password
          </label>
          <div class="relative">
            <Lock class="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              id="login-pass"
              type={showPassword ? 'text' : 'password'}
              bind:value={password}
              placeholder="Enter your password"
              class="w-full rounded-lg border border-slate-300 pl-9 pr-10 py-2.5 text-sm focus:outline-none focus:border-purple-500"
              autocomplete="current-password"
            />
            <button
              type="button"
              onclick={() => (showPassword = !showPassword)}
              class="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 p-1 cursor-pointer"
              title={showPassword ? 'Hide password' : 'Show password'}
            >
              {#if showPassword}
                <EyeOff class="w-4 h-4" />
              {:else}
                <Eye class="w-4 h-4" />
              {/if}
            </button>
          </div>
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          class="w-full py-2.5 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-60 text-white text-sm font-semibold shadow-sm transition-colors cursor-pointer"
        >
          {isSubmitting ? 'Signing In...' : 'Sign In'}
        </button>

        <p class="text-[11px] text-center text-slate-500 pt-1">
          Accounts and passwords are issued and managed exclusively by the Tuition Centre Administrator.
        </p>
      </form>
    </div>
  </div>
</div>

<style>
  :global(input::-ms-reveal),
  :global(input::-ms-clear) {
    display: none;
  }
</style>
