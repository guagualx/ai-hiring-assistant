function parseDate(iso) {
  if (!iso) return null;
  // 后端存的是无时区标记的 UTC 时间，统一按 UTC 解析，避免差 8 小时
  const value = /(Z|[+-]\d{2}:?\d{2})$/.test(iso) ? iso : `${iso}Z`;
  const time = new Date(value);
  return Number.isNaN(time.getTime()) ? null : time;
}

export function relativeTime(iso) {
  const time = parseDate(iso);
  if (!time) return "";
  const diff = Date.now() - time.getTime();
  if (diff < 60 * 1000) return "刚刚";
  if (diff < 3600 * 1000) return `${Math.floor(diff / 60000)}分钟前`;
  if (diff < 86400 * 1000) return `${Math.floor(diff / 3600000)}小时前`;
  if (diff < 7 * 86400 * 1000) return `${Math.floor(diff / 86400000)}天前`;
  return time.toLocaleDateString();
}

export function formatDateTime(iso) {
  const time = parseDate(iso);
  return time ? time.toLocaleString() : "";
}
