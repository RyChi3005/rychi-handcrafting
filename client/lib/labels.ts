import type { Dictionary } from "@/i18n/get-dictionary";

/** Labels shared by every message review (product inquiry and custom request). */
export function reviewLabels(dict: Dictionary) {
  const i = dict.inquiry;
  return {
    message: i.message,
    messageHelp: i.messageHelp,
    reset: i.reset,
    edited: i.edited,
    copy: i.copy,
    copied: i.copied,
    copyFailed: i.copyFailed,
    continueTo: i.continueTo,
    continueToPrefilled: i.continueToPrefilled,
    opened: i.opened,
    noPrefill: i.noPrefill,
    notConfigured: i.notConfigured,
    lengthHint: i.lengthHint,
    emailDraft: i.emailDraft,
    sendTo: i.sendTo,
    copyAddress: i.copyAddress,
    addressCopied: i.addressCopied,
    ai: i.ai,
  };
}
