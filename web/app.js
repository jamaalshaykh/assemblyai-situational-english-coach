(() => {
  "use strict";

  const LK = window.LivekitClient;
  const $ = (id) => document.getElementById(id);
  let room = null;
  let telemetryConnected = false;
  let finalCount = 0;
  let interruptionCount = 0;
  let finalAt = null;
  let speakingAt = null;
  let seenFinal = new Set();
  let rawSttTranscripts = [];
  let sttModelName = "assemblyai-stt-3-7-realtime-agent";

  function setText(id, value) { $(id).textContent = value == null || value === "" ? "N/A" : String(value); }
  function setStatus(status) {
    const label = status === "speaking" ? "Speaking" : status === "thinking" ? "Thinking" : status === "interrupted" ? "Interrupted" : status === "listening" ? "Listening" : "Idle";
    [$("state-badge"), $("llm-state"), $("tts-state")].forEach((node) => {
      node.textContent = label;
      node.className = `badge ${status}`;
    });
    if (status === "thinking") $("llm-state").classList.add("thinking");
    if (status === "speaking") $("tts-state").classList.add("speaking");
  }
  function setConnection(connected) {
    $("connection-status").textContent = connected ? "Connected" : "Disconnected";
    $("connection-dot").classList.toggle("live", connected);
  }
  function showError(message) { $("error-message").textContent = message || ""; }
  function formatMs(value) { return value == null || Number.isNaN(Number(value)) ? "N/A" : `${Math.round(Number(value))} ms`; }
  function formatUsage(usage) {
    if (!usage) return "N/A";
    const input = usage.input_tokens ?? usage.prompt_tokens;
    const output = usage.output_tokens ?? usage.completion_tokens;
    const total = usage.total_tokens ?? (input != null && output != null ? input + output : null);
    if (total == null) return "N/A";
    return `${total} total${input != null ? ` · ${input} in` : ""}${output != null ? ` · ${output} out` : ""}`;
  }
  function addHistory(text) {
    const item = document.createElement("div");
    item.className = "history-item";
    item.dir = "auto";
    item.textContent = text;
    $("transcript-history").prepend(item);
  }
  function formatConfidence(value) {
    if (value == null || value === "") return "N/A";
    const number = Number(value);
    return Number.isFinite(number) ? `${(number <= 1 ? number * 100 : number).toFixed(1)}%` : String(value);
  }
  function exportRawStt() {
    const lines = [
      "ASSEMBLYAI — RAW TRANSCRIPTION REPORT",
      "",
      `Model: ${sttModelName}`,
      "",
      "---------------------------------------",
    ];
    if (!rawSttTranscripts.length) {
      lines.push("No finalized AssemblyAI transcripts recorded.");
    } else {
      rawSttTranscripts.forEach((entry, index) => {
        lines.push(
          `TURN ${index + 1}`,
          `Timestamp: ${entry.timestamp}`,
          `Language: ${entry.language || "N/A"}`,
          `Language confidence: ${formatConfidence(entry.confidence)}`,
          "",
          entry.text,
          "",
          "---------------------------------------",
        );
      });
    }
    const blob = new Blob(["\ufeff" + lines.join("\n") + "\n"], { type: "text/plain;charset=utf-8" });
    const link = document.createElement("a");
    const stamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d{3}Z$/, "Z");
    const objectUrl = URL.createObjectURL(blob);
    link.href = objectUrl;
    link.download = `assemblyai_raw_stt_${stamp}.txt`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
  }
  function handleTranscript(message, source = "livekit") {
    if (!message.text) return;
    const isFinal = message.phase === "final";
    if (!isFinal) {
      $("partial-transcript").textContent = message.text;
      return;
    }
    $("partial-transcript").textContent = "Listening for the next phrase…";
    $("final-transcript").textContent = message.text;
    setText("llm-input", message.text);
    if (message.language) setText("detected-language", message.language);
    finalAt = performance.now();
    setText("end-of-turn", new Date().toLocaleTimeString());
    if (source === "telemetry") {
      rawSttTranscripts.push({
        timestamp: message.timestamp || new Date().toISOString(),
        language: message.language,
        confidence: message.language_confidence ?? message.confidence,
        text: message.text,
      });
    }
    const key = message.turn_id || message.text;
    if (!seenFinal.has(key)) {
      seenFinal.add(key);
      finalCount += 1;
      setText("completed-turns", finalCount);
      addHistory(message.text);
      if (source !== "telemetry" && !telemetryConnected) {
        rawSttTranscripts.push({
          timestamp: message.timestamp || new Date().toISOString(),
          language: message.language,
          confidence: message.language_confidence ?? message.confidence,
          text: message.text,
        });
      }
    }
  }
  function handleTelemetry(message) {
    if (!message || !message.type) return;
    if (message.type === "config") {
      const stt = message.stt || {};
      setText("stt-model", stt.model);
      sttModelName = stt.model || sttModelName;
      setText("stt-steering", stt.language_codes ? stt.language_codes.join(" + ") : "N/A");
      setText("tts-voice", message.tts?.voice);
      setText("tts-language", message.tts?.language);
      setText("llm-model", message.llm?.model);
      return;
    }
    if (message.type === "state") {
      setStatus(message.state);
      if (message.state === "speaking") {
        speakingAt = performance.now();
        setText("playback-status", "Playing");
      } else if (message.state === "listening") {
        setText("playback-status", "Idle");
      }
      return;
    }
    if (message.type === "interrupted") {
      interruptionCount += 1;
      setText("interruptions", interruptionCount);
      setText("interruption-status", message.reason || "Interrupted");
      setStatus("interrupted");
      return;
    }
    if (message.type === "transcript") {
      handleTranscript(message, "telemetry");
      setText("speech-start", message.phase === "partial" ? new Date().toLocaleTimeString() : $("speech-start").textContent);
      return;
    }
    if (message.type === "llm_response") {
      setText("llm-output", message.text);
      setText("llm-model", message.model);
      setText("llm-latency", formatMs(message.latency_ms));
      if (finalAt != null) setText("voice-latency", formatMs(performance.now() - finalAt));
      return;
    }
    if (message.type === "tts") {
      setText("tts-input", message.text);
      setText("tts-voice", message.voice);
      setText("tts-language", message.language);
      setText("playback-status", message.status || "Queued");
      setText("synthesis-latency", formatMs(message.synthesis_latency_ms));
      return;
    }
    if (message.type === "usage") setText("token-usage", formatUsage(message.usage));
  }
  function decodeData(payload) {
    try { return JSON.parse(new TextDecoder().decode(payload)); } catch { return null; }
  }
  function handleTranscription(segments) {
    const text = (segments || []).map((segment) => segment.text || "").join(" ").trim();
    if (!text) return;
    const final = segments.every((segment) => segment.final);
    handleTranscript({ type: "transcript", phase: final ? "final" : "partial", text, language: segments[0]?.language });
  }
  function attachAudioTrack(track) {
    if (!track || track.kind !== LK.Track.Kind.Audio) return;
    const attached = track.attach();
    const elements = Array.isArray(attached) ? attached : [attached];
    elements.forEach((element) => {
      element.autoplay = true;
      element.controls = false;
      element.setAttribute("aria-hidden", "true");
      element.style.display = "none";
      document.body.appendChild(element);
      const playPromise = element.play();
      if (playPromise?.catch) {
        playPromise.catch((error) => showError(`Audio playback was blocked: ${error.message || error}`));
      }
    });
  }
  function detachAudioTrack(track) {
    if (!track) return;
    track.detach().forEach((element) => element.remove());
  }
  function wireRoom(nextRoom) {
    const events = LK.RoomEvent;
    nextRoom.on(events.Connected, () => { setConnection(true); $("telemetry-note").textContent = "Live telemetry connected"; });
    nextRoom.on(events.Disconnected, () => { setConnection(false); setStatus("idle"); });
    nextRoom.on(events.ConnectionStateChanged, (state) => { $("connection-status").textContent = state; });
    nextRoom.on(events.DataReceived, (payload, _participant, _kind, topic) => {
      if (topic !== "coach.telemetry") return;
      const message = decodeData(payload);
      if (message) { telemetryConnected = true; handleTelemetry(message); }
    });
    nextRoom.on(events.TranscriptionReceived, (segments) => handleTranscription(segments));
    nextRoom.on(events.TrackSubscribed, (track) => attachAudioTrack(track));
    nextRoom.on(events.TrackUnsubscribed, (track) => detachAudioTrack(track));
    nextRoom.on(events.ActiveSpeakersChanged, (speakers) => {
      const local = speakers.find((speaker) => speaker.identity === nextRoom.localParticipant.identity);
      const level = Math.max(0, Math.min(1, local?.audioLevel || 0));
      $("mic-level").style.width = `${Math.round(level * 100)}%`;
    });
  }
  async function startConversation() {
    if (!LK) { showError("LiveKit browser SDK failed to load."); return; }
    showError("");
    $("start-button").disabled = true;
    rawSttTranscripts = [];
    seenFinal.clear();
    finalCount = 0;
    setText("completed-turns", finalCount);
    try {
      const roomName = `coach-${crypto.randomUUID().slice(0, 12)}`;
      const identity = `learner-${crypto.randomUUID().slice(0, 8)}`;
      const response = await fetch(`/api/token?room=${encodeURIComponent(roomName)}&identity=${encodeURIComponent(identity)}`);
      const config = await response.json();
      if (!response.ok) throw new Error(config.error || "Unable to issue a LiveKit token.");
      room = new LK.Room({ adaptiveStream: true, dynacast: true });
      wireRoom(room);
      await room.connect(config.url, config.token, { autoSubscribe: true });
      if (typeof room.startAudio === "function") {
        await room.startAudio();
      }
      room.remoteParticipants.forEach((participant) => {
        participant.trackPublications.forEach((publication) => {
          if (publication.isSubscribed && publication.track) attachAudioTrack(publication.track);
        });
      });
      $("end-button").disabled = false;
      $("mute-button").disabled = false;
      $("session-room").textContent = config.room;
      setStatus("listening");
      room.localParticipant.setMicrophoneEnabled(true).catch((error) => {
        showError(`Microphone access is unavailable: ${error.message || error}`);
      });
    } catch (error) {
      showError(error.message || String(error));
      $("start-button").disabled = false;
      if (room) await room.disconnect();
      room = null;
    }
  }
  async function endConversation() {
    if (room) await room.disconnect();
    room = null;
    $("start-button").disabled = false;
    $("end-button").disabled = true;
    $("mute-button").disabled = true;
    $("session-room").textContent = "No active room";
    $("mic-level").style.width = "0";
    $("telemetry-note").textContent = "Session ended";
  }
  async function toggleMute() {
    if (!room) return;
    const enabled = !room.localParticipant.isMicrophoneEnabled;
    await room.localParticipant.setMicrophoneEnabled(enabled);
    $("mute-button").textContent = enabled ? "Mute microphone" : "Unmute microphone";
  }
  $("start-button").addEventListener("click", startConversation);
  $("end-button").addEventListener("click", endConversation);
  $("mute-button").addEventListener("click", toggleMute);
  $("export-stt-button").addEventListener("click", exportRawStt);
})();
