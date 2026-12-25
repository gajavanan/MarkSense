<script>
  import { onMount } from 'svelte';
  import {
    usersStore,
    auditLogStore,
    questionsStore,
    completedTestsStore,
    topicNotesStore,
    mergeStudentsIntoUsers
  } from '$lib/stores/centerData';
  import { apiClient } from '$lib/api/client';
  import { openStudentEvaluation } from '$lib/stores/evaluationStore';
  import {
    TEACHER_ACTIVITY,
    STUDENT_ACTIVITY,
    RECENT_STUDENT_EVENTS
  } from '$lib/data/seedData';
  import {
    credentialsStore,
    createAccount,
    updateCredentials,
    toggleAccountStatus,
    updateAdminPassword,
    buildNamePrefixes,
    jumpToUserDashboard,
    currentUser
  } from '$lib/stores/auth';
  import { activeTheme } from '$lib/stores/theme';
  import {
    UserPlus,
    Lock,
    Unlock,
    Shield,
    History,
    Users,
    BookOpen,
    FileCheck2,
    StickyNote,
    Search,
    Eye,
    EyeOff,
    Copy,
    KeyRound,
    Pencil,
    Check,
    X,
    RefreshCw,
    Activity,
    Clock,
    CheckCircle2
  } from 'lucide-svelte';

  let adminTab = $state('activity'); // 'activity' | 'vault'

  // Live attempt sync from localStorage (marksense_active_attempt_v1)
  let liveAttempt = $state(null);
  if (typeof window !== 'undefined') {
    try {
      const raw = window.localStorage.getItem('marksense_active_attempt_v1');
      if (raw) liveAttempt = JSON.parse(raw);
    } catch {
      // ignore
    }
  }

  // Sync unified student list from /admin/overview when backend is reachable
  onMount(async () => {
    try {
      const res = await apiClient.get('/admin/overview');
      if (Array.isArray(res.data?.students)) {
        mergeStudentsIntoUsers(res.data.students);
      }
    } catch {
      // Offline fallback uses STUDENT_ACTIVITY + usersStore
    }
  });

  function openEvaluateForStudent(s) {
    openStudentEvaluation(s.id, 'evaluation');
    jumpToUserDashboard({ id: 'tch_01', loginId: 'Meer198814' });
  }

  let studentActivityList = $derived.by(() => {
    const byId = new Map();
    for (const stu of STUDENT_ACTIVITY) {
      byId.set(stu.id, stu);
    }
    for (const u of $usersStore) {
      if ((u.role || '').toUpperCase() !== 'STUDENT') continue;
      const existing = byId.get(u.id);
      byId.set(u.id, {
        id: u.id,
        name: u.full_name || u.name || existing?.name || u.id,
        loginId: u.login_id || u.loginId || existing?.loginId || u.id,
        batch: u.batch || existing?.batch || 'Batch A',
        lastActive: existing?.lastActive || 'Recently',
        completedTestsCount: u.completed_tests_count ?? existing?.completedTestsCount ?? 0,
        w13Status: u.w13_status || existing?.w13Status || 'Not Started',
        avgMasteryPercent:
          u.avg_mastery_percent !== undefined ? u.avg_mastery_percent : existing?.avgMasteryPercent ?? null,
        weakestTopic: u.weakest_topic || existing?.weakestTopic || 'No evidence yet'
      });
    }
    return Array.from(byId.values()).map((stu) => {
      if (stu.id === 'STU_A01' && liveAttempt) {
        const answeredCount = Object.keys(liveAttempt.answers || {}).length;
        const status = liveAttempt.submitted
          ? 'Submitted (Pending Written Marking)'
          : `In Progress (Autosaved ${answeredCount}/10)`;
        return {
          ...stu,
          lastActive: 'Just now',
          w13Status: status
        };
      }
      return stu;
    });
  });

  // Activity Monitor Filters
  let actBatchFilter = $state('All'); // 'All' | 'Batch A' | 'Batch B'
  let actStatusFilter = $state('All'); // 'All' | 'Submitted' | 'In Progress' | 'Graded & Released' | 'Not Started'
  let actSearch = $state('');

  let filteredStudentActivity = $derived(
    studentActivityList.filter((s) => {
      if (actBatchFilter !== 'All' && s.batch !== actBatchFilter) return false;
      if (actStatusFilter !== 'All') {
        if (actStatusFilter === 'Submitted' && !s.w13Status.startsWith('Submitted')) return false;
        if (actStatusFilter === 'In Progress' && !s.w13Status.startsWith('In Progress')) return false;
        if (actStatusFilter === 'Graded & Released' && s.w13Status !== 'Graded & Released') return false;
        if (actStatusFilter === 'Not Started' && s.w13Status !== 'Not Started') return false;
      }
      const q = actSearch.trim().toLowerCase();
      if (q) {
        const hay = `${s.name} ${s.loginId} ${s.batch} ${s.weakestTopic}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    })
  );

  let w13ActiveCount = $derived(
    studentActivityList.filter((s) => s.w13Status !== 'Not Started').length
  );

  // Master Admin Security Card
  let newAdminPass = $state('');
  let showAdminPass = $state(false);
  let adminPassMsg = $state('');

  function handleAdminPasswordUpdate(e) {
    e.preventDefault();
    const res = updateAdminPassword(newAdminPass);
    if (!res.ok) {
      adminPassMsg = res.error;
      return;
    }
    newAdminPass = '';
    adminPassMsg = 'Master Admin password updated successfully.';
    pushAudit('Admin updated Master Admin password (Gaja200627).');
  }

  // Provision Account Form
  let name = $state('');
  let role = $state('TEACHER');
  let subject = $state('Mathematics');
  let batch = $state('Batch A');
  let assignedLoginId = $state('User199004');
  let assignedPassword = $state('US04');
  let showFormPass = $state(false);
  let formError = $state('');
  let formSuccess = $state('');

  function suggestCredentials(fullName, targetRole, targetBatch) {
    const creds = $credentialsStore;
    const { prefix4, passPrefix } = buildNamePrefixes(fullName || 'User');
    if (targetRole === 'TEACHER') {
      const count = creds.filter((u) => u.role === 'teacher').length + 1;
      const num = String(count).padStart(2, '0');
      return {
        id: `${prefix4}1990${num}`,
        pass: `${passPrefix}${num}`
      };
    }
    const count =
      creds.filter((u) => u.role === 'student' && u.batch === targetBatch).length + 1;
    const num = String(count).padStart(2, '0');
    const yearCode = targetBatch === 'Batch B' ? '2012' : '2011';
    return {
      id: `${prefix4}${yearCode}${num}`,
      pass: `${passPrefix}${num}`
    };
  }

  function syncSuggestedCredentials() {
    const { id, pass } = suggestCredentials(name, role, batch);
    assignedLoginId = id;
    assignedPassword = pass;
  }

  function generateRandomPassword() {
    const { passPrefix } = buildNamePrefixes(name || 'User');
    const twoDigits = String(Math.floor(10 + Math.random() * 90));
    assignedPassword = `${passPrefix}${twoDigits}`;
    showFormPass = true;
  }

  async function handleCreateAccount(e) {
    e.preventDefault();
    formError = '';
    formSuccess = '';
    const res = createAccount({
      name,
      role,
      batch,
      subject,
      loginId: assignedLoginId,
      password: assignedPassword
    });
    if (!res.ok) {
      formError = res.error;
      return;
    }

    try {
      await apiClient.post('/admin/accounts', {
        name: res.account.name,
        role: res.account.role,
        batch: res.account.batch,
        subject: res.account.subject,
        login_id: res.account.loginId,
        password: res.account.password
      });
    } catch {
      // Local store fallback already saved if backend offline
    }

    usersStore.update((list) => [
      {
        id: res.account.id,
        student_id: res.account.role === 'student' ? res.account.id : undefined,
        name: res.account.name,
        full_name: res.account.name,
        loginId: res.account.loginId,
        login_id: res.account.loginId,
        password: res.account.password,
        role: res.account.role.toUpperCase(),
        batch: res.account.batch,
        classLevel: 'Class 10',
        subject: res.account.subject,
        bankAccess: res.account.bankAccess,
        topicHistory: []
      },
      ...list
    ]);

    pushAudit(
      `Provisioned ${res.account.role.toUpperCase()} account "${res.account.name}" (Login ID: ${res.account.loginId}).`
    );
    formSuccess = `Created ${res.account.loginId} for ${res.account.name}.`;
    name = '';
    syncSuggestedCredentials();
  }

  // Vault Filters
  let roleFilter = $state('All'); // 'All' | 'teacher' | 'student'
  let batchFilter = $state('All'); // 'All' | 'Batch A' | 'Batch B'
  let searchQuery = $state('');

  // Vault row states
  let visiblePasswords = $state({});
  let showAllPasswords = $state(true);
  let copiedId = $state(null);
  let editingUserId = $state(null);
  let editLoginId = $state('');
  let editPassword = $state('');
  let editError = $state('');

  function toggleShowPassword(id) {
    visiblePasswords = { ...visiblePasswords, [id]: !visiblePasswords[id] };
  }

  function copyCredentials(u) {
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      navigator.clipboard.writeText(`Login ID: ${u.loginId} | Password: ${u.password}`);
    }
    copiedId = u.id;
    setTimeout(() => {
      if (copiedId === u.id) copiedId = null;
    }, 1500);
  }

  function startEdit(u) {
    editingUserId = u.id;
    editLoginId = u.loginId;
    editPassword = u.password;
    editError = '';
  }

  async function saveEdit(u) {
    editError = '';
    const res = updateCredentials(u.id, editLoginId, editPassword);
    if (!res.ok) {
      editError = res.error;
      return;
    }
    try {
      await apiClient.patch(`/admin/accounts/${u.id}/credentials`, {
        login_id: editLoginId.trim(),
        password: editPassword
      });
    } catch {
      // Local credentialsStore already updated if backend offline
    }
    usersStore.update((list) =>
      list.map((item) =>
        item.id === u.id
          ? { ...item, loginId: editLoginId.trim(), login_id: editLoginId.trim(), password: editPassword }
          : item
      )
    );
    pushAudit(`Updated Login ID / Password for ${u.name} (ID: ${editLoginId}).`);
    editingUserId = null;
  }

  function handleToggleStatus(u) {
    const next = toggleAccountStatus(u.id);
    pushAudit(
      `${next ? 'Activated' : 'Suspended'} account for ${u.name} (${u.loginId}).`
    );
  }

  function toggleBankAccess(u) {
    const nextVal = !u.bankAccess;
    credentialsStore.update((list) =>
      list.map((item) => (item.id === u.id ? { ...item, bankAccess: nextVal } : item))
    );
    usersStore.update((list) =>
      list.map((item) => (item.id === u.id ? { ...item, bankAccess: nextVal } : item))
    );
    pushAudit(
      `${nextVal ? 'Granted' : 'Revoked'} Question Bank access for ${u.name} (${u.loginId}).`
    );
  }

  function pushAudit(action) {
    const now = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    auditLogStore.update((logs) => [{ id: `LOG_${Date.now()}`, time: now, action }, ...logs]);
  }

  let vaultAccounts = $derived($credentialsStore.filter((u) => u.role !== 'admin'));
  let teacherCount = $derived(vaultAccounts.filter((u) => u.role === 'teacher').length);
  let studentCount = $derived(vaultAccounts.filter((u) => u.role === 'student').length);
  let batchACount = $derived(
    vaultAccounts.filter((u) => u.role === 'student' && u.batch === 'Batch A').length
  );
  let batchBCount = $derived(
    vaultAccounts.filter((u) => u.role === 'student' && u.batch === 'Batch B').length
  );
  let approvedQuestionsCount = $derived(
    $questionsStore.filter((q) => q.status === 'APPROVED').length
  );
  let pendingQuestionsCount = $derived(
    $questionsStore.filter((q) => q.status === 'PENDING').length
  );

  let filteredVault = $derived(
    vaultAccounts.filter((u) => {
      if (roleFilter !== 'All' && u.role !== roleFilter) return false;
      if (batchFilter !== 'All' && u.batch !== batchFilter) return false;
      const q = searchQuery.trim().toLowerCase();
      if (q) {
        const hay = `${u.name} ${u.loginId} ${u.subject} ${u.batch}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    })
  );
</script>

<div class="space-y-6">
  <!-- Admin Identity Banner -->
  <div class="rounded-xl border shadow-sm px-5 py-3.5 flex flex-wrap items-center justify-between gap-2 {$activeTheme === 'midnight-dark'
    ? 'bg-gradient-to-r from-slate-900 via-indigo-950/80 to-slate-900 border-indigo-800/70'
    : 'bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 border-indigo-900/80 text-white'}">
    <div class="flex items-center gap-2.5">
      <Shield class="w-4 h-4 text-indigo-300" />
      <span class="text-sm font-bold text-white">{$currentUser?.name || 'Gajavanan R'}</span>
      <span class="text-xs font-mono px-2.5 py-0.5 rounded-md bg-indigo-500/20 text-indigo-200 border border-indigo-400/30 font-semibold">
        {$currentUser?.loginId || 'Gaja200627'}
      </span>
    </div>
    <span class="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-white/10 text-indigo-100 border border-white/15">
      Master Admin Portal &bull; CBSE Class 10
    </span>
  </div>

  <!-- Top KPI Summary Strip (Always Visible) -->
  <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 flex items-center gap-3">
      <div class="h-10 w-10 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center shrink-0">
        <BookOpen class="w-5 h-5" />
      </div>
      <div>
        <p class="text-[11px] text-slate-500 font-medium">Active Teachers</p>
        <p class="text-lg font-bold text-slate-900">{teacherCount} <span class="text-[11px] font-normal text-slate-500">Class 10</span></p>
      </div>
    </div>

    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 flex items-center gap-3">
      <div class="h-10 w-10 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center shrink-0">
        <Users class="w-5 h-5" />
      </div>
      <div>
        <p class="text-[11px] text-slate-500 font-medium">Enrolled Students</p>
        <p class="text-lg font-bold text-slate-900">{studentCount} <span class="text-[11px] font-normal text-slate-500">(A:{batchACount} • B:{batchBCount})</span></p>
      </div>
    </div>

    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 flex items-center gap-3">
      <div class="h-10 w-10 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center shrink-0">
        <Activity class="w-5 h-5" />
      </div>
      <div>
        <p class="text-[11px] text-slate-500 font-medium">W13 Progress</p>
        <p class="text-lg font-bold text-slate-900">{w13ActiveCount} / {studentCount} <span class="text-[11px] font-normal text-slate-500">Active</span></p>
      </div>
    </div>

    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 flex items-center gap-3">
      <div class="h-10 w-10 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0">
        <FileCheck2 class="w-5 h-5" />
      </div>
      <div>
        <p class="text-[11px] text-slate-500 font-medium">Approved Questions</p>
        <p class="text-lg font-bold text-slate-900">{approvedQuestionsCount} <span class="text-[11px] font-normal text-amber-600">({pendingQuestionsCount} pending)</span></p>
      </div>
    </div>

    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 flex items-center gap-3">
      <div class="h-10 w-10 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center shrink-0">
        <StickyNote class="w-5 h-5" />
      </div>
      <div>
        <p class="text-[11px] text-slate-500 font-medium">Topic Notes / Tests</p>
        <p class="text-lg font-bold text-slate-900">{$topicNotesStore.length} / {$completedTestsStore.length}</p>
      </div>
    </div>
  </div>

  <!-- Admin Navigation Tabs -->
  <div class="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
    <button
      type="button"
      onclick={() => (adminTab = 'activity')}
      class="px-4 py-2 rounded-lg text-sm font-medium shadow-sm transition-all cursor-pointer {adminTab === 'activity'
        ? 'bg-purple-600 text-white border border-purple-600'
        : 'bg-white text-slate-700 border border-slate-200 hover:bg-indigo-50/70 hover:border-indigo-200'}"
    >
      1. Teacher &amp; Student Activity
    </button>
    <button
      type="button"
      onclick={() => (adminTab = 'vault')}
      class="px-4 py-2 rounded-lg text-sm font-medium shadow-sm transition-all cursor-pointer {adminTab === 'vault'
        ? 'bg-purple-600 text-white border border-purple-600'
        : 'bg-white text-slate-700 border border-slate-200 hover:bg-indigo-50/70 hover:border-indigo-200'}"
    >
      2. Credential Vault &amp; Account Provisioning
    </button>
  </div>

  {#if adminTab === 'activity'}
    <!-- SECTION A: TEACHER ACTIVITY OVERVIEW -->
    <div class="space-y-3">
      <h2 class="text-base font-bold text-slate-900 flex items-center gap-2">
        <Activity class="w-5 h-5 text-purple-600" />
        Teacher Activity Overview (CBSE Class 10)
      </h2>

      <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {#each TEACHER_ACTIVITY as t (t.id)}
          <div
            role="button"
            tabindex="0"
            onclick={() => jumpToUserDashboard(t)}
            onkeydown={(e) => e.key === 'Enter' && jumpToUserDashboard(t)}
            class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 flex flex-col justify-between space-y-4 cursor-pointer hover:border-indigo-400 hover:shadow-md transition"
          >
            <div>
              <div class="flex items-start justify-between gap-2">
                <div>
                  <h3 class="text-sm font-bold text-slate-900">{t.name}</h3>
                  <p class="text-xs text-slate-500">{t.subject}</p>
                </div>
                <span class="text-[11px] font-mono px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-semibold">
                  {t.loginId}
                </span>
              </div>

              <div class="flex items-center gap-1.5 text-[11px] text-emerald-700 font-medium mt-2">
                <span class="h-2 w-2 rounded-full bg-emerald-500"></span>
                Last active: {t.lastActive}
              </div>

              <div class="grid grid-cols-2 gap-2.5 mt-4">
                <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                  <p class="text-[11px] text-slate-500">Questions Approved</p>
                  <p class="text-sm font-bold text-slate-900">
                    {t.approvedQuestions} <span class="text-[11px] font-normal text-amber-600">({t.pendingQuestions} pending)</span>
                  </p>
                </div>
                <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                  <p class="text-[11px] text-slate-500">Papers Published</p>
                  <p class="text-sm font-bold text-slate-900">
                    {t.papersPublished} <span class="text-[11px] font-normal text-slate-500">({t.papersRange})</span>
                  </p>
                </div>
                <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                  <p class="text-[11px] text-slate-500">Written Graded</p>
                  <p class="text-sm font-bold text-slate-900">
                    {t.answersGraded}
                    {#if t.pendingGrading > 0}
                      <span class="text-[11px] font-semibold text-amber-600">({t.pendingGrading} pending)</span>
                    {/if}
                  </p>
                </div>
                <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                  <p class="text-[11px] text-slate-500">Topic Notes</p>
                  <p class="text-sm font-bold text-slate-900">{t.topicNotesAuthored}</p>
                </div>
              </div>
            </div>

            <div class="pt-3 border-t border-slate-100 space-y-1">
              <p class="text-[11px] font-semibold text-slate-600">Recent Actions:</p>
              {#each t.recentActions as act}
                <p class="text-xs text-slate-700 flex items-start gap-1.5">
                  <CheckCircle2 class="w-3.5 h-3.5 text-purple-600 shrink-0 mt-0.5" />
                  <span>{act}</span>
                </p>
              {/each}
              <div class="pt-2 flex justify-end">
                <span class="text-xs font-semibold text-indigo-600">Open Teacher View &rarr;</span>
              </div>
            </div>
          </div>
        {/each}
      </div>
    </div>

    <!-- SECTION B: STUDENT ACTIVITY MONITOR + LIVE STREAM -->
    <div class="grid grid-cols-1 xl:grid-cols-12 gap-6">
      <div class="xl:col-span-8 bg-white rounded-xl border border-slate-200 shadow-sm p-5">
        <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 class="text-base font-bold text-slate-900">
              Student Activity Monitor ({filteredStudentActivity.length} / {studentActivityList.length})
            </h2>
            <p class="text-xs text-slate-500">Real-time W13 assessment &amp; mastery status across Batch A &amp; Batch B</p>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <select bind:value={actBatchFilter} class="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white">
              <option value="All">All (60)</option>
              <option value="Batch A">Batch A (30)</option>
              <option value="Batch B">Batch B (30)</option>
            </select>

            <select bind:value={actStatusFilter} class="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white">
              <option value="All">All Statuses</option>
              <option value="Submitted">Submitted</option>
              <option value="In Progress">In Progress</option>
              <option value="Graded & Released">Graded &amp; Released</option>
              <option value="Not Started">Not Started</option>
            </select>

            <div class="relative">
              <Search class="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                bind:value={actSearch}
                placeholder="Search student or ID..."
                class="rounded-lg border border-slate-300 pl-8 pr-3 py-1.5 text-xs w-44"
              />
            </div>
          </div>
        </div>

        <div class="overflow-x-auto max-h-[420px] overflow-y-auto border border-slate-200 rounded-lg">
          <table class="w-full text-left border-collapse text-xs">
            <thead class="bg-slate-50 text-slate-600 sticky top-0 border-b border-slate-200">
              <tr>
                <th class="py-2.5 px-3 font-semibold">Student</th>
                <th class="py-2.5 px-3 font-semibold">Login ID</th>
                <th class="py-2.5 px-3 font-semibold">Batch</th>
                <th class="py-2.5 px-3 font-semibold">Last Active</th>
                <th class="py-2.5 px-3 font-semibold">Tests</th>
                <th class="py-2.5 px-3 font-semibold">W13 Status</th>
                <th class="py-2.5 px-3 font-semibold">Mastery</th>
                <th class="py-2.5 px-3 font-semibold">Weakest Topic</th>
                <th class="py-2.5 px-3 font-semibold text-right">View</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              {#each filteredStudentActivity as s (s.id)}
                <tr
                  onclick={() => jumpToUserDashboard(s)}
                  class="cursor-pointer hover:bg-indigo-50/60 transition"
                >
                  <td class="py-2.5 px-3 font-semibold text-slate-900">{s.name}</td>
                  <td class="py-2.5 px-3 font-mono text-slate-700">{s.loginId}</td>
                  <td class="py-2.5 px-3 text-slate-600">{s.batch}</td>
                  <td class="py-2.5 px-3 text-slate-500">{s.lastActive}</td>
                  <td class="py-2.5 px-3 font-medium text-slate-800">{s.completedTestsCount}/6</td>
                  <td class="py-2.5 px-3">
                    <span class="px-2 py-0.5 rounded-full text-[11px] font-semibold {s.w13Status.startsWith('Submitted')
                      ? 'bg-amber-50 text-amber-700 border border-amber-200'
                      : s.w13Status.startsWith('In Progress')
                        ? 'bg-blue-50 text-blue-700 border border-blue-200'
                        : s.w13Status === 'Graded & Released'
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          : 'bg-slate-100 text-slate-600'}">
                      {s.w13Status}
                    </span>
                  </td>
                  <td class="py-2.5 px-3 font-semibold text-slate-800">
                    {s.avgMasteryPercent !== null ? `${s.avgMasteryPercent}%` : 'No evidence yet'}
                  </td>
                  <td class="py-2.5 px-3 text-slate-600">{s.weakestTopic}</td>
                  <td class="py-2.5 px-3 text-right font-semibold whitespace-nowrap space-x-2">
                    <button
                      type="button"
                      onclick={(e) => { e.stopPropagation(); openEvaluateForStudent(s); }}
                      class="text-purple-700 hover:underline cursor-pointer"
                    >
                      Evaluate
                    </button>
                    <span class="text-indigo-600">Open Student View &rarr;</span>
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </div>

      <!-- Live Student Activity Stream -->
      <div class="xl:col-span-4 bg-white rounded-xl border border-slate-200 shadow-sm p-5">
        <h3 class="text-base font-bold text-slate-900 flex items-center gap-2 mb-4">
          <Clock class="w-4 h-4 text-purple-600" />
          Live Student Activity Stream
        </h3>
        <div class="space-y-3">
          {#each RECENT_STUDENT_EVENTS as evt (evt.id)}
            {@const idMatch = evt.text.match(/\(([A-Za-z0-9]+)\s*•/)}
            <button
              type="button"
              onclick={() => idMatch && jumpToUserDashboard({ loginId: idMatch[1] })}
              class="w-full text-left p-3 rounded-lg bg-slate-50 border border-slate-200 hover:border-indigo-400 hover:bg-indigo-50/50 transition cursor-pointer"
            >
              <p class="text-xs text-slate-800 font-medium">{evt.text}</p>
              <p class="text-[11px] text-slate-400 mt-1">{evt.time}</p>
            </button>
          {/each}
        </div>
      </div>
    </div>
  {:else}
    <!-- TAB 2: CREDENTIAL VAULT & ACCOUNT PROVISIONING -->
    <!-- Master Admin Security + Provision Account -->
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <div class="lg:col-span-4 bg-white rounded-xl border border-slate-200 shadow-sm p-5">
        <div class="flex items-center gap-2 mb-3">
          <Shield class="w-5 h-5 text-purple-600" />
          <h2 class="text-base font-bold text-slate-900">Master Admin Security</h2>
        </div>
        <p class="text-xs text-slate-500 mb-4">
          Admin Login ID: <span class="font-mono font-bold text-slate-800">Gaja200627</span>
        </p>

        <form onsubmit={handleAdminPasswordUpdate} class="space-y-3">
          <div>
            <label class="block text-xs font-semibold text-slate-600 mb-1" for="adm-new-pass">
              Update Master Password
            </label>
            <div class="relative">
              <input
                id="adm-new-pass"
                type={showAdminPass ? 'text' : 'password'}
                bind:value={newAdminPass}
                placeholder="Enter new master password"
                class="w-full rounded-lg border border-slate-300 px-3 py-2 pr-9 text-sm"
              />
              <button
                type="button"
                onclick={() => (showAdminPass = !showAdminPass)}
                class="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 cursor-pointer"
              >
                {#if showAdminPass}<EyeOff class="w-4 h-4" />{:else}<Eye class="w-4 h-4" />{/if}
              </button>
            </div>
          </div>
          <button
            type="submit"
            class="w-full py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold cursor-pointer"
          >
            Update Master Password
          </button>
          {#if adminPassMsg}
            <p class="text-xs text-emerald-700 font-medium">{adminPassMsg}</p>
          {/if}
        </form>
      </div>

      <!-- Provision Account Form -->
      <div class="lg:col-span-8 bg-white rounded-xl border border-slate-200 shadow-sm p-5">
        <div class="flex items-center gap-2 mb-4">
          <UserPlus class="w-5 h-5 text-purple-600" />
          <h2 class="text-base font-bold text-slate-900">Provision Account (Class 10 Maths &amp; Science)</h2>
        </div>

        <form onsubmit={handleCreateAccount} class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          <div>
            <label class="block text-xs font-semibold text-slate-600 mb-1" for="prov-name">Full Name</label>
            <input id="prov-name" type="text" bind:value={name} oninput={syncSuggestedCredentials} placeholder="e.g., Priya Venkatesh" class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600 mb-1" for="prov-role">Role</label>
            <select id="prov-role" bind:value={role} onchange={syncSuggestedCredentials} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
              <option value="TEACHER">Teacher</option>
              <option value="STUDENT">Student</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600 mb-1" for="prov-batch">Batch</label>
            <select
              id="prov-batch"
              bind:value={batch}
              onchange={syncSuggestedCredentials}
              disabled={role === 'TEACHER'}
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white disabled:bg-slate-100"
            >
              {#if role === 'TEACHER'}
                <option value="Both Batches">Both Batches</option>
              {:else}
                <option value="Batch A">Batch A</option>
                <option value="Batch B">Batch B</option>
              {/if}
            </select>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600 mb-1" for="prov-subj">Subject</label>
            <select id="prov-subj" bind:value={subject} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
              <option value="Mathematics">Mathematics</option>
              <option value="Science">Science</option>
              <option value="Mathematics & Science">Mathematics &amp; Science</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600 mb-1" for="prov-id">Assigned Login ID</label>
            <input id="prov-id" type="text" bind:value={assignedLoginId} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-600 mb-1" for="prov-pass">Password</label>
            <div class="flex gap-1.5">
              <div class="relative flex-1">
                <input
                  id="prov-pass"
                  type={showFormPass ? 'text' : 'password'}
                  bind:value={assignedPassword}
                  placeholder="Set password"
                  class="w-full rounded-lg border border-slate-300 px-3 py-2 pr-8 text-sm"
                />
                <button
                  type="button"
                  onclick={() => (showFormPass = !showFormPass)}
                  class="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 cursor-pointer"
                >
                  {#if showFormPass}<EyeOff class="w-3.5 h-3.5" />{:else}<Eye class="w-3.5 h-3.5" />{/if}
                </button>
              </div>
              <button
                type="button"
                onclick={generateRandomPassword}
                class="px-2.5 py-2 rounded-lg border border-slate-300 hover:bg-slate-50 text-xs font-semibold text-slate-700 shrink-0 cursor-pointer"
                title="Auto-Generate Password"
              >
                <RefreshCw class="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          <div class="sm:col-span-2 lg:col-span-3 flex flex-wrap items-center justify-between gap-2 pt-1">
            <div class="text-xs">
              {#if formError}<span class="text-red-600 font-medium">{formError}</span>{/if}
              {#if formSuccess}<span class="text-emerald-700 font-medium">{formSuccess}</span>{/if}
            </div>
            <button
              type="submit"
              class="inline-flex items-center gap-1.5 px-5 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 text-white text-xs font-semibold cursor-pointer"
            >
              <UserPlus class="w-4 h-4" /> Create Account
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- Teacher & Student Credential Vault Table -->
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5">
      <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div class="flex items-center gap-2">
          <KeyRound class="w-5 h-5 text-purple-600" />
          <h2 class="text-base font-bold text-slate-900">
            Teacher &amp; Student Credential Vault ({vaultAccounts.length})
          </h2>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <div class="flex rounded-lg border border-slate-200 overflow-hidden text-xs font-semibold">
            <button type="button" onclick={() => (roleFilter = 'All')} class="px-3 py-1.5 cursor-pointer {roleFilter === 'All' ? 'bg-purple-600 text-white' : 'bg-white text-slate-700'}">
              All ({vaultAccounts.length})
            </button>
            <button type="button" onclick={() => (roleFilter = 'teacher')} class="px-3 py-1.5 cursor-pointer {roleFilter === 'teacher' ? 'bg-purple-600 text-white' : 'bg-white text-slate-700'}">
              Teachers ({teacherCount})
            </button>
            <button type="button" onclick={() => (roleFilter = 'student')} class="px-3 py-1.5 cursor-pointer {roleFilter === 'student' ? 'bg-purple-600 text-white' : 'bg-white text-slate-700'}">
              Students ({studentCount})
            </button>
          </div>

          <button
            type="button"
            onclick={() => (showAllPasswords = !showAllPasswords)}
            class="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700 cursor-pointer"
          >
            {showAllPasswords ? 'Hide Passwords' : 'Show Passwords'}
          </button>

          <select bind:value={batchFilter} class="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white">
            <option value="All">All Batches</option>
            <option value="Batch A">Batch A</option>
            <option value="Batch B">Batch B</option>
          </select>

          <div class="relative">
            <Search class="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              bind:value={searchQuery}
              placeholder="Search name or Login ID..."
              class="rounded-lg border border-slate-300 pl-8 pr-3 py-1.5 text-xs w-48"
            />
          </div>
        </div>
      </div>

      {#if editError}
        <p class="text-xs text-red-600 font-medium mb-2">{editError}</p>
      {/if}

      <div class="overflow-x-auto max-h-[440px] overflow-y-auto border border-slate-200 rounded-lg">
        <table class="w-full text-left border-collapse text-xs">
          <thead class="bg-slate-50 text-slate-600 sticky top-0 border-b border-slate-200">
            <tr>
              <th class="py-2.5 px-3 font-semibold">User Name</th>
              <th class="py-2.5 px-3 font-semibold">Role</th>
              <th class="py-2.5 px-3 font-semibold">Batch &amp; Subject</th>
              <th class="py-2.5 px-3 font-semibold">Login ID</th>
              <th class="py-2.5 px-3 font-semibold">Password</th>
              <th class="py-2.5 px-3 font-semibold">Bank Access</th>
              <th class="py-2.5 px-3 font-semibold">Status</th>
              <th class="py-2.5 px-3 font-semibold text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            {#each filteredVault as u (u.id)}
              <tr class="hover:bg-slate-50/70">
                <td class="py-2.5 px-3 font-semibold text-slate-900">
                  <button
                    type="button"
                    onclick={() => jumpToUserDashboard(u)}
                    class="text-left hover:text-indigo-600 hover:underline cursor-pointer"
                  >
                    {u.name}
                  </button>
                </td>
                <td class="py-2.5 px-3">
                  <span class="px-2 py-0.5 rounded-full text-[11px] font-semibold uppercase {u.role === 'teacher' ? 'bg-indigo-50 text-indigo-700' : 'bg-slate-100 text-slate-700'}">
                    {u.role}
                  </span>
                </td>
                <td class="py-2.5 px-3 text-slate-600">{u.batch} • {u.subject}</td>
                <td class="py-2.5 px-3 font-mono font-semibold text-slate-800">
                  {#if editingUserId === u.id}
                    <input type="text" bind:value={editLoginId} class="w-24 rounded border border-purple-400 px-1.5 py-0.5 text-xs font-mono" />
                  {:else}
                    {u.loginId}
                  {/if}
                </td>
                <td class="py-2.5 px-3">
                  {#if editingUserId === u.id}
                    <input type="text" bind:value={editPassword} class="w-24 rounded border border-purple-400 px-1.5 py-0.5 text-xs font-mono" />
                  {:else}
                    <div class="flex items-center gap-1.5">
                      <span class="font-mono text-slate-700">
                        {showAllPasswords || visiblePasswords[u.id] ? u.password : '••••••••'}
                      </span>
                      <button type="button" onclick={(e) => { e.stopPropagation(); toggleShowPassword(u.id); }} class="text-slate-400 hover:text-slate-700 cursor-pointer" title="Show/Hide Password">
                        {#if visiblePasswords[u.id]}<EyeOff class="w-3.5 h-3.5" />{:else}<Eye class="w-3.5 h-3.5" />{/if}
                      </button>
                      <button type="button" onclick={(e) => { e.stopPropagation(); copyCredentials(u); }} class="text-slate-400 hover:text-purple-600 cursor-pointer" title="Copy ID & Password">
                        {#if copiedId === u.id}<Check class="w-3.5 h-3.5 text-emerald-600" />{:else}<Copy class="w-3.5 h-3.5" />{/if}
                      </button>
                    </div>
                  {/if}
                </td>
                <td class="py-2.5 px-3">
                  {#if u.role === 'teacher'}
                    <button
                      type="button"
                      onclick={(e) => { e.stopPropagation(); toggleBankAccess(u); }}
                      class="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold cursor-pointer {u.bankAccess ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'}"
                    >
                      {#if u.bankAccess}<Unlock class="w-3 h-3" /> Enabled{:else}<Lock class="w-3 h-3" /> Locked{/if}
                    </button>
                  {:else}
                    <span class="text-slate-400">—</span>
                  {/if}
                </td>
                <td class="py-2.5 px-3">
                  <button
                    type="button"
                    onclick={(e) => { e.stopPropagation(); handleToggleStatus(u); }}
                    class="px-2 py-0.5 rounded-full text-[11px] font-semibold cursor-pointer {u.active ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-red-50 text-red-700 border border-red-200'}"
                  >
                    {u.active ? 'Active' : 'Suspended'}
                  </button>
                </td>
                <td class="py-2.5 px-3 text-right">
                  {#if editingUserId === u.id}
                    <div class="inline-flex items-center gap-1">
                      <button type="button" onclick={() => saveEdit(u)} class="p-1 rounded bg-purple-600 text-white cursor-pointer" title="Save">
                        <Check class="w-3.5 h-3.5" />
                      </button>
                      <button type="button" onclick={() => (editingUserId = null)} class="p-1 rounded bg-slate-200 text-slate-700 cursor-pointer" title="Cancel">
                        <X class="w-3.5 h-3.5" />
                      </button>
                    </div>
                  {:else}
                    <div class="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onclick={(e) => { e.stopPropagation(); jumpToUserDashboard(u); }}
                        class="px-2.5 py-1 rounded bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-semibold cursor-pointer"
                      >
                        {u.role === 'student' ? 'Jump to Student' : 'Open View'}
                      </button>
                      <button
                        type="button"
                        onclick={(e) => { e.stopPropagation(); startEdit(u); }}
                        class="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-300 hover:bg-slate-100 text-slate-700 font-semibold cursor-pointer"
                      >
                        <Pencil class="w-3 h-3" /> Edit / Reset
                      </button>
                    </div>
                  {/if}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </div>

    <!-- Live Audit Log -->
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5">
      <div class="flex items-center gap-2 mb-3">
        <History class="w-5 h-5 text-purple-600" />
        <h2 class="text-base font-bold text-slate-900">Live Audit Log</h2>
      </div>
      <div class="space-y-2 max-h-48 overflow-y-auto">
        {#each $auditLogStore as log (log.id)}
          <div class="flex items-center justify-between text-xs py-1.5 px-3 rounded-lg bg-slate-50 border border-slate-100">
            <span class="text-slate-800">{log.action}</span>
            <span class="text-slate-400 font-mono shrink-0 ml-2">{log.time}</span>
          </div>
        {/each}
      </div>
    </div>
  {/if}
</div>
