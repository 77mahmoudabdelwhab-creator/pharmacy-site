// Settings for the customer page. Edit this file, then upload the folder to your hosting.
// The "anon" key is PUBLIC by design (it can only read the catalog and send questions).
// NEVER put the secret "service_role" key here.
window.PHARMACY_CONFIG = {
  name: "صيدلية الدكتور أحمد العمدة",
  phone: "01017847176",          // shown as a call button
  whatsapp: "201017847176",      // international format, digits only (Egypt = 20 + number without the first 0)
  address: "",                   // optional
  hours: "مفتوحة 24 ساعة",       // shown in the contact tab
  showPrices: true,
  welcome: "أهلاً بك في صيدلية الدكتور أحمد العمدة 👋 اعرف المتاح من الأدوية والكوزمتكس، واسأل الصيدلي، وارفع روشتتك.",

  // Leave both empty to preview the page with demo data (nothing is sent anywhere).
  supabaseUrl: "https://mranxlwpmxfmthdkdevt.supabase.co",
  anonKey: "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im1yYW54bHdwbXhmbXRoZGtkZXZ0Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTYxNTA2MjgsImV4cCI6MjExMTcyNjYyOH0.3ajEJ8E0KCvsnBSkp8d6B41hLQaEEGowL43HCCDvi00"  // public "anon" key
};
