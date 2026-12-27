const SOUND_PREFERENCE_KEY = "image-automl-notification-sound";
let audioContext: AudioContext | null = null;
let pendingTone = false;

export function notificationSoundEnabled(): boolean {
  if (typeof window === "undefined") return true;
  return window.localStorage.getItem(SOUND_PREFERENCE_KEY) !== "off";
}

export function setNotificationSoundEnabled(enabled: boolean): void {
  window.localStorage.setItem(SOUND_PREFERENCE_KEY, enabled ? "on" : "off");
  if (!enabled) pendingTone = false;
}

function getAudioContext(): AudioContext | null {
  if (typeof window === "undefined" || !window.AudioContext) return null;
  audioContext ??= new window.AudioContext();
  return audioContext;
}

function playTone(context: AudioContext): void {
  if (context.state !== "running") { pendingTone = true; return; }
  pendingTone = false;
  const oscillator = context.createOscillator();
  const gain = context.createGain();
  const start = context.currentTime;
  oscillator.type = "sine";
  oscillator.frequency.setValueAtTime(784, start);
  oscillator.frequency.setValueAtTime(1046, start + 0.16);
  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.exponentialRampToValueAtTime(0.28, start + 0.03);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.46);
  oscillator.connect(gain);
  gain.connect(context.destination);
  oscillator.start(start);
  oscillator.stop(start + 0.48);
  oscillator.onended = () => { oscillator.disconnect(); gain.disconnect(); };
}

export function unlockNotificationAudio(): void {
  const context = getAudioContext();
  if (!context) return;
  void context.resume().then(() => {
    if (pendingTone && notificationSoundEnabled()) playTone(context);
  }).catch(() => undefined);
}

export function playNotificationTone(): void {
  if (!notificationSoundEnabled() || typeof window === "undefined") return;
  const context = getAudioContext();
  if (!context) return;
  if (context.state === "running") {
    playTone(context);
    return;
  }
  pendingTone = true;
  void context.resume().then(() => {
    if (pendingTone && notificationSoundEnabled()) playTone(context);
  }).catch(() => undefined);
}
