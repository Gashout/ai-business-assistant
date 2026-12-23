/** "1:00 pm", always in Malaysia time, even if the phone is set to another country. */
export const timeInMalaysia = (iso: string) =>
  new Date(iso).toLocaleTimeString("en-MY", { timeZone: "Asia/Kuala_Lumpur", hour: "numeric", minute: "2-digit" });
