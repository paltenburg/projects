// Central storage client; activate only after provisioning the database.
export class DevelopmentListSync {
  constructor({url,publishableKey}) {
    if (!url || !publishableKey || new URL(url).protocol !== 'https:') throw Error('Database nog niet geconfigureerd');
    this.endpoint = new URL('/rest/v1/rpc/ontwikkelpunten_sync', url);
    this.publishableKey = publishableKey;
    this.storageKey = 'paltenburg.projects.ontwikkelpunten.shared.access.v1';
    this.token = null;
    this.revision = null;
    this.busy = false;
  }
  async unlock(code) {
    code = code.trim();
    if (!/^[0-9a-f]{64}$/i.test(code)) throw Error('Ongeldige toegangscode');
    const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(code.toLowerCase()));
    this.token = Array.from(new Uint8Array(digest), x => x.toString(16).padStart(2,'0')).join('');
    try {
      const state = await this.load();
      try { localStorage.setItem(this.storageKey, this.token); } catch {}
      return state;
    } catch (e) {
      this.token = null;
      throw e;
    }
  }
  async restore() {
    try { this.token = localStorage.getItem(this.storageKey); } catch { return null; }
    if (!this.token) return null;
    try { return await this.load(); } catch (e) {
      if (e.status === 401) this.lock();
      throw e;
    }
  }
  lock() {
    this.token = null;
    this.revision = null;
    try { localStorage.removeItem(this.storageKey); } catch {}
  }
  async request(body) {
    if (!this.token) throw Error('Niet ingelogd');
    const res = await fetch(this.endpoint, {
      method:'POST',
      cache:'no-store',
      headers:{'Content-Type':'application/json', apikey:this.publishableKey},
      body:JSON.stringify({p_token:this.token,...body}),
      signal:AbortSignal.timeout(15000)
    });
    if (!res.ok) {
      const error = Error(res.status === 401 ? 'Ongeldige toegangscode' : 'Serverfout ('+res.status+')');
      error.status = res.status;
      throw error;
    }
    const result = await res.json();
    if (!Number.isSafeInteger(result.revision) || !Array.isArray(result.items)) throw Error('Ongeldig serverantwoord');
    return result;
  }
  async load() {
    if (this.busy) throw Error('Synchronisatie bezig');
    this.busy = true;
    try {
      const state = await this.request({});
      this.revision = state.revision;
      return state;
    } finally { this.busy = false; }
  }
  // Pass the revision of the snapshot being edited, not an implicitly updated revision.
  // Never retry with the new revision automatically: that could overwrite a colleague's changes.
  async save(items, expectedRevision) {
    if (!Number.isSafeInteger(expectedRevision)) throw Error('Geen geldige basisrevisie');
    if (this.busy) throw Error('Synchronisatie bezig');
    this.busy = true;
    try {
      const state = await this.request({p_items:items,p_expected_revision:expectedRevision});
      if (state.conflict) return {saved:false,conflict:true,server:state,local:items};
      if (!state.ok) throw Error('Opslaan mislukt');
      this.revision = state.revision;
      return {saved:true,server:state};
    } finally { this.busy = false; }
  }
}
