import { writable, get } from 'svelte/store';
import { STUDENTS } from '$lib/data/seedData';
import { auditLogStore } from '$lib/stores/centerData';

const CREDENTIALS_KEY = 'marksense_credentials_v2';
const SESSION_KEY = 'marksense_session_v2';
const isBrowser = typeof window !== 'undefined';

if (isBrowser) {
  try {
    window.localStorage.removeItem('marksense_credentials_v1');
    window.localStorage.removeItem('marksense_session_v1');
  } catch {
    // ignore storage errors
  }
}

export function buildNamePrefixes(fullName) {
  const firstWord = (fullName || 'User').trim().split(/\s+/)[0] || 'User';
  const padded = firstWord.padEnd(4, 'x');
  const prefix4 = padded.slice(0, 1).toUpperCase() + padded.slice(1, 4).toLowerCase();
  const passPrefix = padded.slice(0, 2).toUpperCase() + padded.slice(2, 4).toLowerCase();
  return { prefix4, passPrefix };
}

function buildSeededCredentials() {
  const admin = {
    id: 'adm_01',
    loginId: 'Gaja200627',
    password: 'GAja27',
    name: 'Gajavanan R',
    role: 'admin',
    batch: 'All',
    subject: 'Mathematics & Science',
    classLevel: 'Class 10',
    bankAccess: true,
    active: true
  };

  const teachers = [
    {
      id: 'tch_01',
      loginId: 'Meer198814',
      password: 'MEer14',
      name: 'Meera Nair',
      role: 'teacher',
      batch: 'Both Batches',
      subject: 'Mathematics',
      classLevel: 'Class 10',
      bankAccess: true,
      active: true
    },
    {
      id: 'tch_02',
      loginId: 'Ragh198522',
      password: 'RAgh22',
      name: 'Raghavendra Iyer',
      role: 'teacher',
      batch: 'Both Batches',
      subject: 'Science',
      classLevel: 'Class 10',
      bankAccess: true,
      active: true
    },
    {
      id: 'tch_03',
      loginId: 'Anan199109',
      password: 'ANan09',
      name: 'Ananya Krishnan',
      role: 'teacher',
      batch: 'Both Batches',
      subject: 'Mathematics & Science',
      classLevel: 'Class 10',
      bankAccess: true,
      active: true
    }
  ];

  let batchAIdx = 0;
  let batchBIdx = 0;

  const students = STUDENTS.map((s) => {
    const { prefix4, passPrefix } = buildNamePrefixes(s.name);
    const isBatchB = s.batch === 'Batch B';
    const idx = isBatchB ? ++batchBIdx : ++batchAIdx;
    const num = String(idx).padStart(2, '0');
    const yearCode = isBatchB ? '2012' : '2011';

    return {
      id: s.id,
      loginId: `${prefix4}${yearCode}${num}`,
      password: `${passPrefix}${num}`,
      name: s.name,
      role: 'student',
      batch: s.batch,
      subject: 'Mathematics & Science',
      classLevel: 'Class 10',
      bankAccess: false,
      active: true
    };
  });

  return [admin, ...teachers, ...students];
}

function loadCredentials() {
  if (isBrowser) {
    try {
      const raw = window.localStorage.getItem(CREDENTIALS_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length > 0) return parsed;
      }
    } catch {
      // ignore storage errors
    }
  }
  return buildSeededCredentials();
}

function loadSession() {
  if (isBrowser) {
    try {
      const raw = window.localStorage.getItem(SESSION_KEY);
      if (raw) return JSON.parse(raw);
    } catch {
      // ignore storage errors
    }
  }
  return null;
}

export const credentialsStore = writable(loadCredentials());
export const currentUser = writable(loadSession());

if (isBrowser) {
  credentialsStore.subscribe((val) => {
    try {
      window.localStorage.setItem(CREDENTIALS_KEY, JSON.stringify(val));
    } catch {
      // ignore
    }
  });
  currentUser.subscribe((val) => {
    try {
      if (val) {
        window.localStorage.setItem(SESSION_KEY, JSON.stringify(val));
      } else {
        window.localStorage.removeItem(SESSION_KEY);
      }
    } catch {
      // ignore
    }
  });
}

// Backwards-compatible alias for any component reading $authStore
export const authStore = currentUser;

function syncBackendJwt(loginId, password) {
  if (!isBrowser || !loginId || !password) return;
  const baseUrl = import.meta.env?.VITE_API_BASE_URL || '/api/v1';
  fetch(`${baseUrl}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ login_id: loginId, password })
  })
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      if (data?.access_token) {
        window.localStorage.setItem('marksense_token', data.access_token);
        window.localStorage.setItem('marksense_token_v2', data.access_token);
      }
    })
    .catch(() => {});
}

export function login(loginId, password) {
  const cleanId = (loginId || '').trim().toLowerCase();
  const cleanPass = password || '';
  if (!cleanId || !cleanPass) {
    return { ok: false, error: 'Please enter both Login ID and Password.' };
  }

  const creds = get(credentialsStore);
  const match = creds.find(
    (u) => u.loginId.toLowerCase() === cleanId && u.password === cleanPass
  );

  if (!match) {
    return { ok: false, error: 'Invalid Login ID or Password' };
  }

  if (!match.active) {
    return { ok: false, error: 'Account suspended by Admin' };
  }

  const sessionUser = {
    id: match.id,
    loginId: match.loginId,
    name: match.name,
    role: match.role.toUpperCase(), // 'ADMIN' | 'TEACHER' | 'STUDENT'
    batch: match.batch,
    subject: match.subject,
    classLevel: match.classLevel,
    studentId: match.role === 'student' ? match.id : undefined
  };

  currentUser.set(sessionUser);
  syncBackendJwt(match.loginId, cleanPass);
  return { ok: true, user: sessionUser };
}

export function logout() {
  currentUser.set(null);
  if (isBrowser) {
    try {
      window.localStorage.removeItem('marksense_token');
      window.localStorage.removeItem('marksense_token_v2');
    } catch {
      // ignore
    }
  }
}

export function jumpToUserDashboard(targetUser) {
  if (!targetUser) return;
  const creds = get(credentialsStore);
  const match = creds.find(
    (u) =>
      (targetUser.id && u.id === targetUser.id) ||
      (targetUser.loginId && u.loginId.toLowerCase() === targetUser.loginId.toLowerCase())
  );
  if (!match) return;

  currentUser.set({
    id: match.id,
    loginId: match.loginId,
    name: match.name,
    role: match.role.toUpperCase(),
    batch: match.batch,
    subject: match.subject,
    classLevel: match.classLevel || 'Class 10',
    studentId: match.role === 'student' ? match.id : undefined,
    jumpedFromAdmin: true
  });

  syncBackendJwt(match.loginId, match.password);

  const now = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  auditLogStore.update((logs) => [
    {
      id: `LOG_${Date.now()}`,
      time: now,
      action: `Admin opened dashboard view for ${match.name} (${match.loginId})`
    },
    ...logs
  ]);
}

export function returnToAdmin() {
  const creds = get(credentialsStore);
  const admin = creds.find((u) => u.role === 'admin') || {
    id: 'adm_01',
    loginId: 'Gaja200627',
    password: 'GAja27',
    name: 'Gajavanan R',
    role: 'admin',
    batch: 'All',
    subject: 'Mathematics & Science',
    classLevel: 'Class 10'
  };

  currentUser.set({
    id: admin.id,
    loginId: admin.loginId,
    name: admin.name,
    role: 'ADMIN',
    batch: admin.batch,
    subject: admin.subject,
    classLevel: admin.classLevel || 'Class 10',
    jumpedFromAdmin: false
  });
  if (admin.password) syncBackendJwt(admin.loginId, admin.password);
}

export function createAccount({ name, role, batch, subject, loginId, password }) {
  const cleanId = (loginId || '').trim();
  if (!name?.trim() || !cleanId || !password) {
    return { ok: false, error: 'All fields are required.' };
  }

  const creds = get(credentialsStore);
  if (creds.some((u) => u.loginId.toLowerCase() === cleanId.toLowerCase())) {
    return { ok: false, error: `Login ID "${cleanId}" already exists.` };
  }

  const normalizedRole = role.toLowerCase();
  const newAcc = {
    id: cleanId,
    loginId: cleanId,
    password,
    name: name.trim(),
    role: normalizedRole,
    batch: normalizedRole === 'teacher' ? 'Both Batches' : batch || 'Batch A',
    subject: subject || 'Mathematics & Science',
    classLevel: 'Class 10',
    bankAccess: normalizedRole === 'teacher',
    active: true
  };

  credentialsStore.update((list) => [newAcc, ...list]);
  return { ok: true, account: newAcc };
}

export function updateCredentials(userId, newLoginId, newPassword) {
  const cleanId = (newLoginId || '').trim();
  if (!cleanId || !newPassword) {
    return { ok: false, error: 'Login ID and Password cannot be empty.' };
  }

  const creds = get(credentialsStore);
  if (
    creds.some(
      (u) => u.id !== userId && u.loginId.toLowerCase() === cleanId.toLowerCase()
    )
  ) {
    return { ok: false, error: `Login ID "${cleanId}" is already in use.` };
  }

  credentialsStore.update((list) =>
    list.map((u) =>
      u.id === userId ? { ...u, loginId: cleanId, password: newPassword } : u
    )
  );
  return { ok: true };
}

export function toggleAccountStatus(userId) {
  let nextStatus = true;
  credentialsStore.update((list) =>
    list.map((u) => {
      if (u.id === userId) {
        nextStatus = !u.active;
        return { ...u, active: nextStatus };
      }
      return u;
    })
  );
  return nextStatus;
}

export function updateAdminPassword(newPassword) {
  if (!newPassword || newPassword.length < 4) {
    return { ok: false, error: 'Password must be at least 4 characters.' };
  }
  credentialsStore.update((list) =>
    list.map((u) => (u.role === 'admin' ? { ...u, password: newPassword } : u))
  );
  return { ok: true };
}
