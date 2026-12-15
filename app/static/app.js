/* TableFlow arayüz davranışları: bildirimler, adisyon çekmecesi, fetch formları. */
(function () {
  "use strict";

  const ikonlar = () => window.lucide && window.lucide.createIcons();
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));

  // ------------------------------------------------------------ bildirimler
  const BASLIK = {
    success: ["circle-check", "Tamamlandı"],
    danger: ["circle-x", "İşlem yapılamadı"],
    warning: ["triangle-alert", "Dikkat"],
    info: ["info", "Bilgi"],
    trigger: ["bell-ring", "Sistem bildirimi"],
  };
  const kalici = sessionStorage.getItem("tfKaliciBildirim") === "1";

  function bildirim(m) {
    const kutu = $("#toasts");
    if (!kutu) return;
    const [ikon, baslik] = BASLIK[m.tur] || BASLIK.info;
    const t = document.createElement("div");
    t.className = "toast " + m.tur;
    t.setAttribute("role", m.tur === "danger" ? "alert" : "status");
    const sure = m.tur === "danger" ? 9000 : 6500;
    t.innerHTML =
      `<div class="ic"><i data-lucide="${ikon}"></i></div>` +
      `<div><div class="tt">${baslik}${m.tur === "trigger" ? '<span class="src">otomatik</span>' : ""}</div>` +
      `<div class="tm"></div>${m.detay ? '<div class="td"></div>' : ""}</div>` +
      `<button class="x" type="button" aria-label="Kapat"><i data-lucide="x"></i></button>` +
      (kalici ? "" : `<div class="bar-t" style="animation-duration:${sure}ms"></div>`);
    $(".tm", t).textContent = m.mesaj;
    if (m.detay) $(".td", t).textContent = m.detay;
    const kapat = () => { t.classList.add("out"); setTimeout(() => t.remove(), 180); };
    $(".x", t).addEventListener("click", kapat);
    kutu.appendChild(t);
    ikonlar();
    if (!kalici) setTimeout(kapat, sure);
  }
  window.tfBildirim = bildirim;

  // ------------------------------------------------------------ çekmece
  const cekmece = $("#drawer");
  let cekmeceUrl = null;

  async function cekmeceYukle(url, sessiz) {
    if (!cekmece) return;
    cekmeceUrl = url;
    if (!sessiz) cekmece.innerHTML = '<div class="dw-loading">Yükleniyor…</div>';
    document.body.classList.add("drawer-open");
    const r = await fetch(url, { headers: { "X-TF-Parca": "1" } });
    if (r.redirected && !r.url.includes("/cekmece")) { location.href = r.url; return; }
    const korunan = $(".dw-pane", cekmece)?.scrollTop;
    cekmece.innerHTML = await r.text();
    parcaMesajlari(r);
    cekmece.classList.toggle("narrow", !!$(".dw-narrow", cekmece));
    if (sessiz && korunan) { const p = $(".dw-pane", cekmece); if (p) p.scrollTop = korunan; }
    ikonlar();
    cekmeceBagla();
    secimIsaretle();
    const odak = $("[data-autofocus]", cekmece);
    if (odak) odak.focus();
  }

  function parcaMesajlari(r) {
    const h = r.headers.get("X-TF-Mesajlar");
    if (h) { try { JSON.parse(decodeURIComponent(h)).forEach(bildirim); } catch (e) { /* yok say */ } }
  }

  function cekmeceKapat() {
    document.body.classList.remove("drawer-open");
    cekmeceUrl = null;
    secimIsaretle();
    const u = new URL(location.href);
    if (u.searchParams.has("siparis") || u.searchParams.has("masa")) {
      u.searchParams.delete("siparis"); u.searchParams.delete("masa"); u.searchParams.delete("indirim");
      history.replaceState(null, "", u.pathname + u.search);
    }
  }

  function secimIsaretle() {
    $$(".tcard").forEach((k) => k.classList.toggle("sel", !!cekmeceUrl && k.dataset.cekmece === cekmeceUrl.split("?")[0]));
  }

  async function planYenile() {
    const plan = $("#plan");
    if (!plan) return;
    const r = await fetch(location.pathname + "?parca=plan", { headers: { "X-TF-Parca": "1" } });
    if (!r.ok || r.redirected) return;
    plan.innerHTML = await r.text();
    parcaMesajlari(r);
    ikonlar();
    planBagla();
    secimIsaretle();
  }

  function planBagla() {
    $$(".tcard").forEach((k) => k.addEventListener("click", () => cekmeceYukle(k.dataset.cekmece)));
  }

  async function ajaxGonder(form, ekstra) {
    const veri = new FormData(form);
    if (ekstra) for (const [k, v] of Object.entries(ekstra)) veri.set(k, v);
    $$("button", form).forEach((b) => (b.disabled = true));
    let j;
    try {
      const r = await fetch(form.action, {
        method: "POST", body: new URLSearchParams(veri), headers: { "X-TF-Ajax": "1" },
      });
      j = await r.json();
    } catch (e) {
      bildirim({ tur: "danger", mesaj: "Sunucuya ulaşılamadı." });
      $$("button", form).forEach((b) => (b.disabled = false));
      return;
    }
    (j.mesajlar || []).forEach(bildirim);
    const kapanis = j.ok && (j.konum === "/masalar" || form.dataset.kapat === "1");
    if (kapanis) cekmeceKapat();
    else if (cekmeceUrl) await cekmeceYukle(cekmeceUrl, true);
    planYenile();
  }

  function cekmeceBagla() {
    if (!cekmece) return;
    $$("[data-kapat-cekmece]", cekmece).forEach((b) => b.addEventListener("click", cekmeceKapat));

    $$("form[data-ajax]", cekmece).forEach((f) =>
      f.addEventListener("submit", (e) => {
        e.preventDefault();
        if (f.dataset.onay && !confirm(f.dataset.onay)) return;
        ajaxGonder(f, e.submitter && e.submitter.name ? { [e.submitter.name]: e.submitter.value } : null);
      })
    );

    // indirim önizleme: adisyon fonksiyonu indirim parametresiyle yeniden çalışır
    $$("form[data-onizle]", cekmece).forEach((f) =>
      f.addEventListener("submit", (e) => {
        e.preventDefault();
        const u = new URL(cekmeceUrl, location.origin);
        u.searchParams.set("indirim", new FormData(f).get("indirim") || "0");
        cekmeceYukle(u.pathname + u.search, true);
      })
    );

    // kategori çipleri + ürün arama
    const urunler = $$(".product", cekmece);
    const ara = $("#urun-ara", cekmece);
    let kategori = "";
    const suz = () => {
      const q = (ara?.value || "").toLocaleLowerCase("tr");
      urunler.forEach((u) => {
        const uyar = (!kategori || u.dataset.kat === kategori) && (!q || u.dataset.ad.includes(q));
        u.hidden = !uyar;
      });
    };
    $$(".chip", cekmece).forEach((c) =>
      c.addEventListener("click", () => {
        $$(".chip", cekmece).forEach((x) => x.classList.remove("active"));
        c.classList.add("active");
        kategori = c.dataset.kat;
        suz();
      })
    );
    if (ara) ara.addEventListener("input", suz);
  }

  // ------------------------------------------------------------ sayfa geneli
  document.addEventListener("DOMContentLoaded", () => {
    ikonlar();
    (window.TF_MESAJLAR || []).forEach(bildirim);

    planBagla();
    cekmeceBagla();
    if (cekmece && cekmece.dataset.ac) {
      cekmeceUrl = cekmece.dataset.ac;
      document.body.classList.add("drawer-open");
      cekmece.classList.toggle("narrow", !!$(".dw-narrow", cekmece));
      secimIsaretle();
    }
    $(".scrim")?.addEventListener("click", cekmeceKapat);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") { cekmeceKapat(); document.body.classList.remove("dev-open"); }
      if (e.key === "`" && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
        document.body.classList.toggle("dev-open");
      }
    });

    // salon planı yarım dakikada bir sessizce yenilenir
    if ($("#plan")) setInterval(() => { if (!document.hidden) planYenile(); }, 30000);

    // geliştirici paneli (adres #gelistirici ile açılırsa doğrudan açık gelir)
    if (location.hash === "#gelistirici") document.body.classList.add("dev-open");
    $$("[data-dev]").forEach((b) => b.addEventListener("click", () => document.body.classList.toggle("dev-open")));

    // kullanıcı menüsü
    const av = $("#avatar"), um = $("#user-menu");
    if (av && um) {
      av.addEventListener("click", (e) => { e.stopPropagation(); um.hidden = !um.hidden; });
      document.addEventListener("click", (e) => { if (!um.contains(e.target)) um.hidden = true; });
    }

    // saat
    const saat = $("#saat");
    if (saat) {
      const yaz = () => (saat.textContent = new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" }));
      yaz(); setInterval(yaz, 15000);
    }

    // onay isteyen normal formlar
    $$("form[data-onay]:not([data-ajax])").forEach((f) =>
      f.addEventListener("submit", (e) => { if (!confirm(f.dataset.onay)) e.preventDefault(); })
    );
    // değişince gönderilen seçimler
    $$("[data-otomatik]").forEach((el) => el.addEventListener("change", () => el.form.submit()));

    // giriş ekranı: örnek hesabı forma doldur
    $$("[data-hesap]").forEach((b) =>
      b.addEventListener("click", () => {
        const [k, s] = b.dataset.hesap.split("/");
        $("#k").value = k; $("#s").value = s; $("#s").form.requestSubmit();
      })
    );
  });
})();
