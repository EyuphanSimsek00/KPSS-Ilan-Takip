"use strict";

// Sunucudan gelen her metni textContent ile yazıyoruz; ilan başlığındaki bir HTML sayfaya karışmasın diye innerHTML kullanmıyoruz.
const $ = (id) => document.getElementById(id);
const TR = "tr-TR";
const KADEME_ADI = { A: "A", B: "B", INCELE: "İncele", ALARM: "Alarm", D: "D" };
const FILTRELER = ["onemli", "A", "B", "INCELE", "ALARM", "D"];

let durum = null;
let filtre = "onemli";
let gunluk = "takip";
let kapatildi = false;

function el(etiket, sinif, metin) {
  const e = document.createElement(etiket);
  if (sinif) e.className = sinif;
  if (metin !== undefined) e.textContent = metin;
  return e;
}

function tarih(iso) {
  return new Date(iso).toLocaleString(TR, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}

function goreli(iso) {
  const fark = (Date.now() - new Date(iso).getTime()) / 1000;
  if (fark < 60) return "az önce";
  const dk = Math.floor(fark / 60);
  if (dk < 60) return `${dk} dk önce`;
  const sa = Math.floor(dk / 60);
  if (sa < 24) return `${sa} sa önce`;
  return `${Math.floor(sa / 24)} gün önce`;
}

async function getir(yol) {
  const r = await fetch(yol, { cache: "no-store" });
  if (!r.ok) throw new Error(r.status);
  return r.json();
}

function durumCiz(d) {
  const kutu = $("durum");
  kutu.dataset.saglik = d.saglik;
  kutu.dataset.suruyor = d.suruyor ? "1" : "0";
  $("durum-baslik").textContent = d.suruyor ? "Tarama sürüyor" : d.baslik;
  const alt = [];
  if (d.suruyor) alt.push("Şu an kaynaklar okunuyor, bitince bu ekran kendini günceller.");
  else if (d.saglik === "iyi") alt.push("Planlı taramalar zamanında yapılıyor, tüm kaynaklar okunuyor.");
  else if (d.saglik === "dikkat") alt.push("Tarama zamanında yapıldı ama bazı kaynaklar art arda okunamadı.");
  else if (d.kacan) alt.push("Bekçi bir sonraki kontrolünde taramayı kendisi başlatır.");
  else if (d.saglik === "kurulum") alt.push("İlanlar ilk taramadan sonra burada görünür. Taramayı hemen başlatmak için proje klasöründe "
    + ".venv\\Scripts\\python.exe -X utf8 -m takip komutunu çalıştır. Görev Zamanlayıcı kuruluysa bir sonraki planlı taramayı beklemek de yeter.");
  $("durum-alt").textContent = alt.join(" ");
  $("son-tarama").textContent = d.son_tarama ? `${tarih(d.son_tarama)} · ${goreli(d.son_tarama)}` : "kayıt yok";
  $("sonraki-tarama").textContent = tarih(d.sonraki_tarama);
  $("yenileme").textContent = `Yenilendi ${new Date().toLocaleTimeString(TR, { hour: "2-digit", minute: "2-digit", second: "2-digit" })}`;
}

function filtreCiz(sayim) {
  const kutu = $("filtre");
  kutu.replaceChildren();
  const onemli = ["A", "B", "INCELE", "ALARM"].reduce((t, k) => t + (sayim[k]?.toplam || 0), 0);
  for (const f of FILTRELER) {
    const b = el("button", "", f === "onemli" ? "Önemli" : KADEME_ADI[f]);
    const n = f === "onemli" ? onemli : sayim[f]?.toplam || 0;
    b.append(el("small", "", String(n)));
    b.type = "button";
    b.setAttribute("aria-pressed", String(f === filtre));
    b.addEventListener("click", () => { filtre = f; filtreCiz(sayim); ilanGetir(); });
    kutu.append(b);
  }
}

function guvenliUrl(u) {
  try { const x = new URL(u); return ["http:", "https:"].includes(x.protocol) ? x.href : null; } catch { return null; }
}

function ilanCiz(liste) {
  const ul = $("ilanlar");
  ul.replaceChildren();
  $("ilan-bos").hidden = liste.length > 0;
  for (const i of liste) {
    const li = el("li");
    const href = guvenliUrl(i.url);
    const a = el(href ? "a" : "div", "ilan");
    if (href) { a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer"; }
    const rozet = el("span", "rozet", KADEME_ADI[i.kademe] || i.kademe);
    rozet.dataset.k = i.kademe;
    const orta = el("div");
    orta.append(el("div", "ilan-baslik", i.baslik || "(başlıksız)"));
    orta.append(el("div", "ilan-kurum", [i.kurum, i.il].filter(Boolean).join(" · ") || i.kaynak_adi));
    if (i.gerekce) orta.append(el("div", "ilan-gerekce", i.gerekce));
    const yan = el("div", "ilan-yan");
    yan.append(el("b", "", goreli(i.ilk_gorulme)));
    yan.append(document.createTextNode(i.bildirildi ? "Bildirildi" : "Bildirilmedi"));
    if (i.son_basvuru) yan.append(el("div", "", `Son: ${i.son_basvuru}`));
    a.append(rozet, orta, yan);
    li.append(a);
    ul.append(li);
  }
}

function kaynakSatiri(k) {
  const li = el("li");
  li.dataset.d = k.durum;
  const nokta = el("i");
  nokta.setAttribute("aria-hidden", "true");
  const metin = el("div");
  metin.append(el("span", "kaynak-ad", k.ad));
  if (k.durum === "hata") metin.append(el("span", "kaynak-not", `${k.ardisik_hata} çalıştırmadır okunamıyor · ${(k.son_hata || "").slice(0, 140)}`));
  else if (k.durum === "dikkat") metin.append(el("span", "kaynak-not", k.son_basari ? `Son okuma başarısız (${k.ardisik_hata}. kez)` : "Henüz başarıyla okunmadı"));
  else li.title = `Son okuma ${goreli(k.son_basari)}`;  // Sağlıklı kaynakta satırı tek satır tutuyoruz; ayrıntı fareyle üstüne gelince.
  li.append(nokta, metin);
  return li;
}

function kaynakCiz(kaynaklar) {
  const sorunlu = kaynaklar.filter((k) => k.durum !== "iyi");
  const iyi = kaynaklar.filter((k) => k.durum === "iyi");
  $("kaynak-ozet").textContent = `${kaynaklar.length} kaynak`;
  $("sorunlu").replaceChildren(...sorunlu.map(kaynakSatiri));
  $("saglikli").replaceChildren(...iyi.map(kaynakSatiri));
  $("saglikli-ozet").textContent = `${iyi.length} kaynak sorunsuz`;
  $("saglikli-kutu").hidden = iyi.length === 0;
}

function gunlukCiz(satirlar) {
  const pre = $("gunluk");
  const dipteydi = pre.scrollHeight - pre.scrollTop - pre.clientHeight < 40;
  pre.replaceChildren(...satirlar.map((s) => {
    const sp = el("span", / (ERROR|CRITICAL) /.test(s) ? "h" : / WARNING /.test(s) ? "u" : "", s + "\n");
    return sp;
  }));
  if (dipteydi) pre.scrollTop = pre.scrollHeight;
}

async function ilanGetir() {
  try { ilanCiz(await getir(`/api/ilanlar?kademe=${encodeURIComponent(filtre)}`)); } catch { /* durum kutusu bağlantı hatasını zaten gösteriyor */ }
}

async function gunlukGetir() {
  if (!$("gunluk-kutu").open) return;
  try { gunlukCiz((await getir(`/api/log?ad=${gunluk}`)).satirlar); } catch { /* aynı */ }
}

async function yenile() {
  if (kapatildi) return;
  try {
    durum = await getir("/api/durum");
    durumCiz(durum);
    filtreCiz(durum.sayim);
    kaynakCiz(durum.kaynaklar);
    await Promise.all([ilanGetir(), gunlukGetir()]);
  } catch {
    // Sunucuya ulaşılamıyor: eski veriyi sağlıklıymış gibi göstermeyelim.
    $("durum").dataset.saglik = "bekleniyor";
    $("durum").dataset.suruyor = "0";
    $("durum-baslik").textContent = "Panele ulaşılamıyor";
    $("durum-alt").textContent = "Panel kapanmış olabilir. Masaüstündeki kısayoldan yeniden açabilirsin.";
  }
}

// Sekme arka plandayken seyrek yokluyoruz; yine de sunucu "sekme hâlâ açık" diye kapanmasın.
function zamanla() {
  setTimeout(async () => { await yenile(); zamanla(); }, document.hidden ? 60000 : 10000);
}

document.querySelectorAll("#gunluk-sec button").forEach((b) => b.addEventListener("click", () => {
  gunluk = b.dataset.ad;
  document.querySelectorAll("#gunluk-sec button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  gunlukGetir();
}));
$("gunluk-kutu").addEventListener("toggle", gunlukGetir);
document.addEventListener("visibilitychange", () => { if (!document.hidden) yenile(); });

$("kapat").addEventListener("click", async () => {
  if (!confirm("Panel kapatılsın mı? Taramalar etkilenmez.")) return;
  kapatildi = true;
  try { await fetch("/api/kapat", { method: "POST", headers: { "X-Panel": "1" } }); } catch { /* sunucu kapanırken bağlantı kopabilir */ }
  $("kapandi").hidden = false;
});

yenile().then(zamanla);
