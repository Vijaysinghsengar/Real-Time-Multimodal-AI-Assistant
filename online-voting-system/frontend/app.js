/**
 * CivicTrust Online Voting System Frontend Controller
 */

const state = {
  election: null,
  voterJwt: null,
  challengeId: null,
  requireBiometric: false,
  regFaceB64: null,
  mfaFace1B64: null,
  mfaFace2B64: null,
  anonToken: null,
  unblindedSig: null,
  selectedCandidateIdx: null,
  demoShares: [],
  regStream: null,
  mfaStream: null,
};

function $(id) { return document.getElementById(id); }

function showOut(id, data) {
  const el = $(id);
  el.classList.remove("hidden");
  el.textContent = typeof data === "string" ? data : JSON.stringify(data, null, 2);
}

function setStep(phaseNum) {
  for (let i = 1; i <= 4; i++) {
    const pill = $(`step-pill-${i}`);
    pill.classList.remove("active", "done");
    if (i < phaseNum) pill.classList.add("done");
    else if (i === phaseNum) pill.classList.add("active");
  }
}

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  const text = await res.text();
  let json;
  try { json = JSON.parse(text); } catch { json = { detail: text }; }
  if (!res.ok) throw new Error(json.detail || `HTTP ${res.status}`);
  return json;
}

// --- Tabs ---
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    $(`tab-${btn.dataset.tab}`).classList.add("active");
    if (btn.dataset.tab === "verify") loadLedgerAndAudit();
  });
});

// --- Load Active Election ---
async function loadElection() {
  const data = await api("/api/ballots/elections");
  if (!data.elections || data.elections.length === 0) return;
  const elec = data.elections[0];
  state.election = elec;

  $("electionTitle").textContent = elec.title;
  $("electionDesc").textContent = elec.description;
  $("statElectionId").textContent = elec.election_id;
  $("statBallots").textContent = elec.total_ballots_cast;
  $("statThreshold").textContent = `${elec.threshold}-of-${elec.total_trustees} Trustees`;

  const pill = $("electionStatusPill");
  pill.textContent = elec.status;
  pill.className = "pill " + (elec.status === "CLOSED" ? "closed" : elec.status === "TALLIED" ? "tallied" : "");

  renderCandidates(elec.candidates);
  if (elec.tally_result) renderTallyChart(elec.tally_result);
}

function renderCandidates(candidates) {
  const list = $("candidateList");
  list.innerHTML = "";
  candidates.forEach((cand, idx) => {
    const card = document.createElement("label");
    card.className = "candidate-card" + (state.selectedCandidateIdx === idx ? " selected" : "");
    card.innerHTML = `
      <input type="radio" name="candidate" value="${idx}" ${state.selectedCandidateIdx === idx ? "checked" : ""} />
      <div>
        <strong>${cand.name}</strong> <span class="muted small">(${cand.party})</span>
        <div class="muted small">${cand.platform || ""}</div>
      </div>
    `;
    card.addEventListener("click", () => {
      state.selectedCandidateIdx = idx;
      renderCandidates(candidates);
      if (state.unblindedSig) $("btnCastVote").disabled = false;
    });
    list.appendChild(card);
  });
}

// --- Webcam Helpers ---
async function startCam(videoEl, onReady) {
  const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 480, height: 360 } });
  videoEl.srcObject = stream;
  videoEl.classList.remove("hidden");
  onReady(stream);
}

function captureFrameB64(videoEl) {
  const canvas = document.createElement("canvas");
  canvas.width = videoEl.videoWidth || 320;
  canvas.height = videoEl.videoHeight || 240;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(videoEl, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/jpeg", 0.9);
}

$("btnToggleCamReg").addEventListener("click", async () => {
  try {
    await startCam($("camVideoReg"), (s) => {
      state.regStream = s;
      $("camActionsReg").classList.remove("hidden");
    });
  } catch (err) {
    alert("Webcam unavailable: " + err.message);
  }
});

$("btnCaptureReg").addEventListener("click", () => {
  state.regFaceB64 = captureFrameB64($("camVideoReg"));
  $("regFaceStatus").textContent = "Face frame captured ✓";
});

$("btnToggleCamMfa").addEventListener("click", async () => {
  try {
    await startCam($("camVideoMfa"), (s) => {
      state.mfaStream = s;
      $("btnCaptureMfa").classList.remove("hidden");
    });
  } catch (err) {
    alert("Webcam unavailable: " + err.message);
  }
});

$("btnCaptureMfa").addEventListener("click", () => {
  state.mfaFace1B64 = captureFrameB64($("camVideoMfa"));
  setTimeout(() => {
    state.mfaFace2B64 = captureFrameB64($("camVideoMfa"));
    $("mfaFaceStatus").textContent = "Liveness pair captured ✓";
  }, 300);
});

// --- Phase 1: Register ---
$("registerForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const out = await api("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        id_type: $("regIdType").value,
        national_id: $("regNationalId").value,
        full_name: $("regFullName").value,
        contact: $("regContact").value,
        password: $("regPassword").value,
        face_image_b64: state.regFaceB64,
      }),
    });
    showOut("regOutput", out);
    $("loginIdType").value = $("regIdType").value;
    $("loginNationalId").value = $("regNationalId").value;
    $("loginPassword").value = $("regPassword").value;
    setStep(2);
  } catch (err) {
    showOut("regOutput", { error: err.message });
  }
});

// --- Phase 2: Login & MFA ---
$("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const out = await api("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        id_type: $("loginIdType").value,
        national_id: $("loginNationalId").value,
        password: $("loginPassword").value,
        delivery_channel: $("loginChannel").value,
      }),
    });
    state.challengeId = out.challenge_id;
    state.requireBiometric = out.require_biometric;
    $("mfaForm").classList.remove("hidden");
    $("otpBanner").innerHTML = `OTP dispatched via <strong>${out.delivery_channel}</strong>. ` +
      (out.demo_otp_code ? `Demo OTP: <code>${out.demo_otp_code}</code>` : "");
    if (out.demo_otp_code) $("mfaOtpInput").value = out.demo_otp_code;
    $("mfaBioBox").classList.toggle("hidden", !out.require_biometric);
    showOut("mfaOutput", out);
  } catch (err) {
    showOut("mfaOutput", { error: err.message });
  }
});

$("mfaForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const out = await api("/api/auth/verify-mfa", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        challenge_id: state.challengeId,
        otp_code: $("mfaOtpInput").value,
        face_image_b64: state.mfaFace1B64,
        face_frame2_b64: state.mfaFace2B64,
      }),
    });
    state.voterJwt = out.access_token;
    showOut("mfaOutput", {
      authenticated: true,
      voter: out.full_name,
      has_voted: out.has_voted,
      biometric: out.biometric,
    });
    if (!out.has_voted) {
      $("btnBlindToken").disabled = false;
      setStep(3);
    }
  } catch (err) {
    showOut("mfaOutput", { error: err.message });
  }
});

// --- Phase 3: Chaum Blind Token ---
$("btnBlindToken").addEventListener("click", async () => {
  if (!state.election || !state.voterJwt) return;
  try {
    const rawToken = window.OVSCrypto.randomHexToken(24);
    const blindPub = state.election.blind_signature_public_key;
    const { blindedMessage, blindingFactor } = await window.OVSCrypto.clientBlindToken(blindPub, rawToken);

    const res = await api("/api/auth/issue-blind-token", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${state.voterJwt}`,
      },
      body: JSON.stringify({
        election_id: state.election.election_id,
        blinded_message: blindedMessage,
      }),
    });

    const unblinded = window.OVSCrypto.clientUnblindSignature(
      blindPub,
      res.blind_signature,
      blindingFactor
    );
    state.anonToken = rawToken;
    state.unblindedSig = unblinded;

    // Discard JWT context conceptually for anonymous phase
    $("btnBlindToken").disabled = true;
    if (state.selectedCandidateIdx !== null) $("btnCastVote").disabled = false;
    setStep(4);

    showOut("blindOutput", {
      status: res.message,
      sent_blinded_message_preview: blindedMessage.slice(0, 32) + "...",
      local_unblinded_token: rawToken,
      local_unblinded_sig_preview: unblinded.slice(0, 32) + "...",
    });
  } catch (err) {
    showOut("blindOutput", { error: err.message });
  }
});

// --- Phase 4: Client-Side Encryption + Cast ---
$("btnCastVote").addEventListener("click", async () => {
  if (!state.election || !state.anonToken || state.selectedCandidateIdx === null) return;
  try {
    const numCands = state.election.candidates.length;
    const encBallot = await window.OVSCrypto.clientEncryptBallot(
      state.election.paillier_public_key,
      numCands,
      state.selectedCandidateIdx
    );

    // Notice: NO Authorization JWT header is sent to the decoupled Ballot Box!
    const receipt = await api("/api/ballots/cast", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        election_id: state.election.election_id,
        anonymous_token: state.anonToken,
        unblinded_signature: state.unblindedSig,
        ciphertexts: encBallot.ciphertexts,
        binary_proofs: encBallot.binary_proofs,
        sum_proof: encBallot.sum_proof,
      }),
    });

    $("btnCastVote").disabled = true;
    $("receiptHashInput").value = receipt.receipt_hash;
    showOut("castOutput", {
      message: "Encrypted ballot accepted & committed to SHA-256 Merkle Blockchain!",
      receipt_hash: receipt.receipt_hash,
      block_index: receipt.block_index,
      merkle_root: receipt.merkle_root,
      zkp_verified: receipt.zkp_verified,
      client_encrypted_ciphertext_0_preview: encBallot.ciphertexts[0].slice(0, 36) + "...",
    });
    await loadElection();
  } catch (err) {
    showOut("castOutput", { error: err.message });
  }
});

// --- Receipt Verification & Blockchain Explorer ---
$("verifyReceiptForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const h = $("receiptHashInput").value.trim();
    const res = await api(`/api/ballots/verify/${encodeURIComponent(h)}`);
    showOut("verifyOutput", res);
  } catch (err) {
    showOut("verifyOutput", { error: err.message });
  }
});

async function loadLedgerAndAudit() {
  if (!state.election) return;
  try {
    const data = await api(`/api/ballots/ledger/${encodeURIComponent(state.election.election_id)}`);
    const a = data.audit;
    $("auditSummary").innerHTML = `
      <div class="audit-item"><span>Blockchain</span><strong>${a.blockchain_valid ? "VALID ✓" : "TAMPERED ✗"}</strong></div>
      <div class="audit-item"><span>Blocks</span><strong>${a.total_blocks}</strong></div>
      <div class="audit-item"><span>Ballots Cast</span><strong>${a.total_ballots_cast}</strong></div>
      <div class="audit-item"><span>Valid ZKPs</span><strong>${a.valid_zkp_ballots} / ${a.total_ballots_cast}</strong></div>
      <div class="audit-item"><span>Checked-in Voters</span><strong>${a.total_voters_checked_in}</strong></div>
      <div class="audit-item"><span>Reconciliation</span><strong>${a.reconciliation_matched ? "MATCHED ✓" : "MISMATCH"}</strong></div>
    `;

    const explorer = $("blockchainExplorer");
    explorer.innerHTML = "";
    data.blocks.slice().reverse().forEach((blk) => {
      const div = document.createElement("div");
      div.className = "block-card";
      const txTypes = blk.transactions.map((t) => t.type).join(", ");
      div.innerHTML = `
        <div class="block-head">
          <strong>Block #${blk.index} — ${txTypes}</strong>
          <span class="muted">${blk.timestamp}</span>
        </div>
        <div>Block Hash: <span class="hash-mono">${blk.block_hash}</span></div>
        <div>Prev Hash: <span class="hash-mono">${blk.prev_hash}</span></div>
        <div>Merkle Root: <span class="hash-mono">${blk.merkle_root}</span></div>
      `;
      explorer.appendChild(div);
    });
  } catch (err) {
    $("auditSummary").textContent = err.message;
  }
}

$("btnRefreshLedger").addEventListener("click", loadLedgerAndAudit);

// --- Admin & Trustee Console ---
function adminHeaders() {
  return {
    "Content-Type": "application/json",
    "X-Admin-Key": $("adminKeyInput").value,
  };
}

$("btnLoadEligible").addEventListener("click", async () => {
  try {
    const res = await api("/api/admin/eligible-preview", { headers: adminHeaders() });
    showOut("adminEligibilityOut", res);
  } catch (err) {
    showOut("adminEligibilityOut", { error: err.message });
  }
});

$("btnAddSampleVoter").addEventListener("click", async () => {
  const randId = "VOT-" + Math.floor(100000 + Math.random() * 899999);
  try {
    const res = await api("/api/admin/eligibility/upload", {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify({
        voters: [{ id_type: "VOTER_ID", national_id: randId, full_name: "Demo Citizen", constituency: "District A" }],
      }),
    });
    showOut("adminEligibilityOut", { added_voter_id: randId, ...res });
  } catch (err) {
    showOut("adminEligibilityOut", { error: err.message });
  }
});

$("createElectionForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const names = $("newElecCands").value.split(",").map((s) => s.trim()).filter(Boolean);
    const candidates = names.map((n, i) => ({ id: `cand-${i + 1}`, name: n, party: "Ballot Option" }));
    const res = await api("/api/admin/elections", {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify({
        election_id: $("newElecId").value.trim(),
        title: $("newElecTitle").value.trim(),
        description: "Custom election deployed via Authority Console",
        candidates,
        threshold: Number($("newElecT").value),
        total_trustees: Number($("newElecN").value),
      }),
    });
    state.demoShares = res.trustee_shares;
    showOut("createElecOut", res);
    await loadElection();
  } catch (err) {
    showOut("createElecOut", { error: err.message });
  }
});

$("btnClosePolls").addEventListener("click", async () => {
  if (!state.election) return;
  try {
    const res = await api(`/api/admin/elections/${encodeURIComponent(state.election.election_id)}/close`, {
      method: "POST",
      headers: adminHeaders(),
    });
    showOut("tallyOutput", res);
    await loadElection();
  } catch (err) {
    showOut("tallyOutput", { error: err.message });
  }
});

$("btnLoadDemoShares").addEventListener("click", async () => {
  if (!state.election) return;
  try {
    const res = await api(`/api/admin/demo-shares/${encodeURIComponent(state.election.election_id)}`, {
      headers: adminHeaders(),
    });
    state.demoShares = res.trustee_shares;
    $("trusteeShareInput").value = JSON.stringify(state.demoShares[0], null, 2);
    showOut("tallyOutput", {
      loaded_shares_count: state.demoShares.length,
      hint: "Submit at least threshold shares one by one (loaded Trustee #1 in box). After submitting #1, click Load again or paste #2.",
      all_demo_shares: state.demoShares,
    });
  } catch (err) {
    showOut("tallyOutput", { error: err.message });
  }
});

$("btnSubmitShare").addEventListener("click", async () => {
  if (!state.election) return;
  try {
    const shareObj = JSON.parse($("trusteeShareInput").value);
    const res = await api("/api/admin/elections/submit-key-share", {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify({ election_id: state.election.election_id, share: shareObj }),
    });
    showOut("tallyOutput", res);
    const nextShare = state.demoShares.find((s) => s.index === shareObj.index + 1);
    if (nextShare) $("trusteeShareInput").value = JSON.stringify(nextShare, null, 2);
    await loadElection();
  } catch (err) {
    showOut("tallyOutput", { error: err.message });
  }
});

$("btnRunTally").addEventListener("click", async () => {
  if (!state.election) return;
  try {
    const res = await api("/api/admin/elections/tally", {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify({ election_id: state.election.election_id }),
    });
    showOut("tallyOutput", res);
    renderTallyChart(res);
    await loadElection();
  } catch (err) {
    showOut("tallyOutput", { error: err.message });
  }
});

function renderTallyChart(tally) {
  const container = $("tallyChart");
  container.innerHTML = "";
  const total = Math.max(1, tally.total_ballots_tallied || 0);
  (tally.candidates || []).forEach((c) => {
    const pct = Math.round((c.votes / total) * 100);
    const row = document.createElement("div");
    row.className = "tally-row";
    row.innerHTML = `
      <div class="tally-row-head">
        <strong>${c.name} <span class="muted small">(${c.party})</span></strong>
        <span>${c.votes} votes (${pct}%)</span>
      </div>
      <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
    `;
    container.appendChild(row);
  });
}

loadElection().catch(console.error);
