const state={workspaceId:localStorage.getItem('complianceWorkspace'),assessmentId:null,assessment:null,compliances:[],documents:[],domain:localStorage.getItem('complianceDomain')||'MCA'};
const $=id=>document.getElementById(id);
const escapeHtml=value=>String(value??'').replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
const status=v=>`<span class="status ${escapeHtml(v)}">${escapeHtml(v||'UNKNOWN')}</span>`;
function notice(message,error=false){$('notice').textContent=message;$('notice').className=error?'error':'';if(message)setTimeout(()=>{if($('notice').textContent===message)$('notice').textContent=''},5000)}
let pendingRequests=0;
async function api(path,options={}){
  pendingRequests++;
  $('reset-assessment').disabled=true;
  try{
    const response=await fetch(path,options);let body={};try{body=await response.json()}catch{}
    if(!response.ok)throw new Error(body.detail||`Request failed (${response.status})`);
    return body;
  }finally{
    pendingRequests--;
    $('reset-assessment').disabled=pendingRequests>0;
  }
}
async function busy(button,task){const text=button.textContent;button.disabled=true;button.textContent='Working…';try{return await task()}finally{button.disabled=false;button.textContent=text}}
function show(view){document.querySelectorAll('.view').forEach(x=>x.classList.toggle('active',x.id===view));document.querySelectorAll('.nav-item').forEach(x=>x.classList.toggle('active',x.dataset.view===view));const active=document.querySelector(`[data-view="${view}"]`);$('page-title').textContent=active?.textContent||'Compliance workspace'}
document.querySelectorAll('.nav-item').forEach(button=>button.onclick=()=>show(button.dataset.view));
function setWorkspace(id,name){state.workspaceId=id;localStorage.setItem('complianceWorkspace',id);$('workspace-label').textContent=name||`Workspace ${id.slice(0,8)}`}
async function ensureWorkspace(){if(state.workspaceId){try{const r=await api(`/company/${state.workspaceId}`);setWorkspace(state.workspaceId,r.company.name);return}catch{localStorage.removeItem('complianceWorkspace');state.workspaceId=null}}const r=await api('/company',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:'Synthetic Phase K Demonstration Company'})});setWorkspace(r.workspace_id,r.company.name)}
function updateDomainChrome(){const domain=state.domain;const count=state.compliances.length;$('brand-domain').textContent=`${domain} workspace`;$('hero-domain').textContent=domain;$('hero-module-count').textContent=`${count} modules`;$('overall-copy').textContent=`Create a company profile, add evidence, then run the deterministic ${domain} workflow.`;$('domain-selector').value=domain;$('shell-domain-selector').value=domain;$('demo-case-field').hidden=domain!=='ESIC';$('epfo-input-field').hidden=domain!=='EPFO';}
async function loadCompliances(){const r=await api(`/compliances?domain=${encodeURIComponent(state.domain)}`);state.compliances=r.compliances;updateDomainChrome();$('module-options').innerHTML=r.compliances.map(x=>`<label><input type="checkbox" value="${x.compliance_id}" checked>${escapeHtml(x.display_name)}</label>`).join('')}
function clearAssessment(){state.assessment=null;state.assessmentId=null;$('overall-status').textContent='No assessment yet';for(const id of ['kpi-ready','kpi-blockers','kpi-review','kpi-workflow'])$(id).textContent='—';$('module-grid').textContent='Run an assessment to see module outcomes.';$('detail-module').innerHTML='';for(const id of ['detail-content','findings-content','remediation-content','critic-content','approval-state','report-content'])$(id).textContent='No assessment loaded.';for(const format of ['pdf','docx']){const link=$(`${format}-download`);link.removeAttribute('href');link.classList.add('disabled')}}
function resetCurrentAssessment(){
  // Wait for active saves/restores so a late response cannot reattach the workspace.
  if(pendingRequests)return;
  if(!window.confirm('Reset current assessment? Company details, dates, selected evidence, and displayed results will be cleared. Saved reports and audit history will be preserved.'))return;
  try{
    // Detach only the browser's active workspace. Historical server records,
    // uploads, reports, and audit trails remain available under their original IDs.
    localStorage.removeItem('complianceWorkspace');
  }catch(err){notice('Unable to reset the saved workspace. Please try again.',true);return;}
  clearWorkspaceView();
  show('company');
  notice('Current assessment reset. Saved reports and audit history have been preserved.');
}
function clearWorkspaceView(){
  state.workspaceId=null;
  state.documents=[];
  $('document-update-note').textContent='';
  $('workspace-label').textContent='No workspace';
  for(const id of ['company-form','upload-form','assessment-form','approval-form','chat-form'])$(id).reset();
  clearAssessment();
  renderDocuments();
  updateDomainChrome();
  $('legal-results').textContent='No legal search run.';
  $('chat-thread').replaceChildren();
}
$('reset-assessment').onclick=resetCurrentAssessment;
// Clear browser-restored controls when no workspace is active, including reloads.
if(!state.workspaceId)clearWorkspaceView();
async function selectDomain(value){if(value!==state.domain)clearAssessment();state.domain=value;localStorage.setItem('complianceDomain',value);await loadCompliances();show('assessment');}
$('domain-selector').onchange=async()=>{await selectDomain($('domain-selector').value)};
$('shell-domain-selector').onchange=async()=>{await selectDomain($('shell-domain-selector').value)};
$('company-form').onsubmit=async e=>{e.preventDefault();const button=e.submitter;await busy(button,async()=>{try{const form=Object.fromEntries(new FormData(e.target));Object.keys(form).forEach(k=>{if(!form[k])delete form[k]});form.workspace_id=state.workspaceId;const r=await api('/company',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(form)});setWorkspace(r.workspace_id,r.company.name);notice('Company profile saved.')}catch(err){notice(err.message,true)}})};
$('upload-form').onsubmit=async e=>{e.preventDefault();if(!state.workspaceId)return notice('Create a company profile first.',true);await busy(e.submitter,async()=>{try{const data=new FormData(e.target);data.set('workspace_id',state.workspaceId);const r=await api('/documents',{method:'POST',body:data});state.documents.push(r.document);renderDocuments();e.target.reset();notice('Document uploaded and available to the orchestrator.')}catch(err){notice(err.message,true)}})};
function renderDocuments(){
  $('document-list').classList.remove('empty');
  $('document-list').innerHTML=state.documents.length?state.documents.map(d=>`<div class="list-row"><div><strong>${escapeHtml(d.file_name)}</strong><div class="meta">${escapeHtml(d.document_type)} · ${d.metadata?.size_bytes||0} bytes</div></div><div class="document-actions">${status('UPLOADED')}<button type="button" class="secondary document-remove" data-document-id="${escapeHtml(d.document_id)}" aria-label="Remove ${escapeHtml(d.file_name)}" title="Remove document"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7"/></svg></button></div></div>`).join(''):'No uploaded documents.';
}
let removalDocumentId=null;
let removingDocument=false;
$('document-list').onclick=e=>{
  const button=e.target.closest('[data-document-id]');
  if(!button)return;
  if(pendingRequests)return notice('Please wait for the current operation to finish.');
  removalDocumentId=button.dataset.documentId;
  $('remove-document-name').textContent=state.documents.find(d=>d.document_id===removalDocumentId)?.file_name||'';
  $('remove-document-error').textContent='';
  $('remove-document-dialog').showModal();
};
$('cancel-document-removal').onclick=()=>{$('remove-document-dialog').close();removalDocumentId=null};
$('remove-document-dialog').oncancel=e=>{if(removingDocument)e.preventDefault();else removalDocumentId=null};
function markAssessmentOutdated(){
  clearAssessment();
  $('overall-status').textContent='Outdated — re-evaluation required';
  $('overall-copy').textContent='A document was removed. Run a new assessment using the remaining or replacement documents.';
  $('document-update-note').textContent='A document was removed. Re-evaluate compliance after uploading any replacement.';
}
$('confirm-document-removal').onclick=async e=>{
  if(!removalDocumentId||removingDocument)return;
  await busy(e.currentTarget,async()=>{
    removingDocument=true;
    $('cancel-document-removal').disabled=true;
    try{
      const r=await api(`/documents/${encodeURIComponent(state.workspaceId)}/${encodeURIComponent(removalDocumentId)}`,{method:'DELETE'});
      state.documents=r.documents;
      renderDocuments();
      if(r.requires_reassessment&&(!state.assessmentId||r.outdated_assessment_ids.includes(state.assessmentId)))markAssessmentOutdated();
      $('chat-thread').replaceChildren();
      $('remove-document-dialog').close();
      removalDocumentId=null;
      notice('Document removed. You can upload a replacement.');
    }catch(err){$('remove-document-error').textContent=err.message}
    finally{removingDocument=false;$('cancel-document-removal').disabled=false}
  });
};
$('assessment-form').onsubmit=async e=>{e.preventDefault();await runAssessment(e.submitter)};
async function runAssessment(button){await ensureWorkspace();return busy(button,async()=>{try{const modules=[...$('module-options').querySelectorAll('input:checked')].map(x=>x.value);const r=await api('/assessment',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({workspace_id:state.workspaceId,domain:state.domain,requested_compliances:modules,use_demo_data:$('demo-data').checked,demo_case:$('demo-case').value,module_contexts:state.domain==='EPFO'&&!$('demo-data').checked?Object.fromEntries(modules.map(id=>[id,JSON.parse($('epfo-input').value)])):{} })});state.assessment=r;state.assessmentId=r.assessment_id;$('document-update-note').textContent='';renderAssessment();await loadSupportingViews();show('dashboard');notice('Deterministic assessment completed.')}catch(err){notice(err.message,true)}})}
function renderAssessment(){const a=state.assessment;if(!a)return;$('overall-status').innerHTML=status(a.overall_readiness);$('overall-copy').textContent=`Critic: ${a.critic_verdict}. Human workflow: ${a.workflow_status}.`;const ready=a.modules.filter(m=>m.outcome==='PASS').length;$('kpi-ready').textContent=`${ready}/${a.modules.length}`;$('kpi-blockers').textContent=a.blocking_findings.length;$('kpi-review').textContent=a.review_findings.length;$('kpi-workflow').textContent=a.workflow_status.replaceAll('_',' ');$('module-grid').classList.remove('empty');$('module-grid').innerHTML=a.modules.map(m=>`<article class="module-card" data-module="${m.module_id}"><h3>${escapeHtml(m.canonical_id)}</h3>${status(m.outcome)} ${status(m.readiness)}<p class="meta">${m.rules.passed} passed · ${m.rules.failed} failed · ${m.rules.review} review</p></article>`).join('');document.querySelectorAll('.module-card').forEach(card=>card.onclick=()=>{$('detail-module').value=card.dataset.module;renderDetail();show('detail')});$('detail-module').innerHTML=a.modules.map(m=>`<option>${escapeHtml(m.module_id)}</option>`).join('');renderDetail()}
function renderDetail(){const m=state.assessment?.modules.find(x=>x.module_id===$('detail-module').value);$('detail-content').innerHTML=m?`<div class="list-row"><strong>${escapeHtml(m.canonical_id)}</strong><div>${status(m.applicability)} ${status(m.readiness)}</div></div><p>Rules evaluated: ${m.rules.evaluated}; passed: ${m.rules.passed}; failed: ${m.rules.failed}; review: ${m.rules.review}; not applicable: ${m.rules.not_applicable}.</p>${renderFindings(m.findings)}`:'Select an assessed module.'}
$('detail-module').onchange=renderDetail;
function renderFindings(rows){return rows?.length?rows.map(f=>`<article class="finding ${escapeHtml(f.status)}"><h3>${escapeHtml(f.title||f.rule_id)}</h3><div>${status(f.status)} <span class="meta">${escapeHtml(f.rule_id)} · ${escapeHtml(f.severity)}</span></div><p>${escapeHtml(f.message)}</p>${f.remediation?`<p><strong>Remediation:</strong> ${escapeHtml(f.remediation)}</p>`:''}</article>`).join(''):'<p class="empty">No findings returned.</p>'}
async function loadSupportingViews(){const id=state.assessmentId;const [f,c,r,a]=await Promise.all([api(`/findings/${id}`),api(`/critic/${id}`),api(`/remediation/${id}`),api(`/approval/${id}`)]);$('findings-content').innerHTML=renderFindings(f.findings)+`<h3>Missing evidence</h3>${f.missing_evidence.length?f.missing_evidence.map(x=>`<div class="list-row">${escapeHtml(x.requirement)}</div>`).join(''):'<p class="empty">No missing evidence requirements returned.</p>'}`;const critic=c.critic;$('critic-content').innerHTML=`${status(critic.verdict)}<p>${escapeHtml(critic.recommended_action)}</p><p class="meta">Effective readiness: ${escapeHtml(critic.effective_readiness)} · ${critic.issues.length} issue(s)</p>`;const actions=r.remediation.actions;$('remediation-content').innerHTML=actions.length?actions.map(x=>`<article class="action ${x.blocking?'blocking':''}"><h3>${escapeHtml(x.module)} · ${escapeHtml(x.priority)}</h3><p>${escapeHtml(x.issue)}</p><p><strong>Next action:</strong> ${escapeHtml(x.required_action)}</p><div class="meta">Owner: ${escapeHtml(x.human_role)}</div></article>`).join(''):'<p class="empty">No remediation actions were generated.</p>';renderApproval(a.approval)}
function renderApproval(a){$('approval-state').innerHTML=`<p>Current state: ${status(a.workflow_status)}</p><p class="meta">${a.decisions.length} recorded decision(s). Machine readiness remains ${escapeHtml(a.machine_assessment.overall_readiness)}.</p>`}
$('approval-form').onsubmit=async e=>{e.preventDefault();if(!state.assessmentId)return notice('Run an assessment first.',true);await busy(e.submitter,async()=>{try{const form=Object.fromEntries(new FormData(e.target));const requested=form.requested_evidence?form.requested_evidence.split(',').map(x=>x.trim()).filter(Boolean):[];const r=await api(`/approval/${state.assessmentId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...form,requested_evidence:requested,recorded_at:new Date().toISOString()})});renderApproval(r.approval);state.assessment.workflow_status=r.approval.workflow_status;renderAssessment();notice('Human decision recorded; machine readiness was not changed.')}catch(err){notice(err.message,true)}})};
$('legal-form').onsubmit=async e=>{e.preventDefault();await busy(e.submitter,async()=>{try{const form=Object.fromEntries(new FormData(e.target));const r=await api('/legal-search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(form)});$('legal-results').classList.remove('empty');$('legal-results').innerHTML=`<p>${status(r.status)}</p><p>${escapeHtml(r.explanation)}</p>${(r.citations||[]).map(c=>`<article class="citation"><h3>${escapeHtml(c.source_title)}</h3><div class="meta">${escapeHtml(c.source_id)} · ${escapeHtml(c.authority)} · ${escapeHtml(c.section_or_rule||c.location||'location unavailable')}</div><blockquote>${escapeHtml(c.quoted_passage)}</blockquote></article>`).join('')||'<p>No citation returned.</p>'}`}catch(err){notice(err.message,true)}})};
$('chat-form').onsubmit=async e=>{e.preventDefault();if(!state.workspaceId)return notice('Create a workspace first.',true);const input=e.target.elements.message;const text=input.value;appendMessage(text,'user');input.value='';await busy(e.submitter,async()=>{try{const r=await api('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({workspace_id:state.workspaceId,message:text,provider:$('chat-provider').value})});appendMessage(r.reply.text,'agent',r.reply.tool_calls)}catch(err){appendMessage(err.message,'agent');notice(err.message,true)}})};
function appendMessage(text,role,tools=[]){const el=document.createElement('div');el.className=`message ${role}`;el.textContent=text;if(tools?.length){const small=document.createElement('small');small.textContent=`Tools: ${tools.join(', ')}`;el.appendChild(small)}$('chat-thread').appendChild(el);$('chat-thread').scrollTop=$('chat-thread').scrollHeight}
$('report-button').onclick=async e=>{if(!state.assessmentId)return notice('Run an assessment first.',true);await busy(e.currentTarget,async()=>{try{const r=await api(`/report/${state.assessmentId}`,{method:'POST'});const report=r.report;$('report-content').classList.remove('empty');$('report-content').innerHTML=`<div class="report-section"><h3>Readiness</h3>${status(report.overall_readiness)}<p>${report.scope_assessed.map(escapeHtml).join(', ')}</p></div><div class="report-section"><h3>Findings</h3><p>${report.blocking_findings.length} blocking · ${report.review_findings.length} review</p></div><div class="report-section"><h3>Human decision</h3><p>${escapeHtml(report.human_decision?.action||'No final decision recorded')}</p></div><details><summary>Structured report</summary><pre class="json">${escapeHtml(JSON.stringify(report,null,2))}</pre></details>`;for(const format of ['pdf','docx']){const link=$(`${format}-download`);link.href=`/report/${state.assessmentId}/export/${format}`;link.classList.remove('disabled')}notice('Structured report generated. PDF and DOCX downloads are ready.')}catch(err){notice(err.message,true)}})};
$('demo-button').onclick=async e=>{await ensureWorkspace();$('demo-data').checked=true;await runAssessment(e.currentTarget)};
(async()=>{try{const epfo=await api('/compliances?domain=EPFO');if(epfo.compliances.length){for(const id of ['domain-selector','shell-domain-selector']){const option=document.createElement('option');option.value='EPFO';option.textContent='EPFO';$(id).appendChild(option)}}else if(state.domain==='EPFO'){state.domain='MCA';localStorage.setItem('complianceDomain','MCA')}await loadCompliances();if(state.workspaceId){const r=await api(`/company/${state.workspaceId}`);setWorkspace(state.workspaceId,r.company.name);const docs=await api(`/documents/${state.workspaceId}`);state.documents=docs.documents;renderDocuments();if(docs.requires_reassessment)markAssessmentOutdated()}}catch(err){notice(err.message,true)}})();
