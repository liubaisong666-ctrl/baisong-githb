(function () {
  const header = document.querySelector(".site-header");
  const toggle = document.querySelector(".nav-toggle");
  const navLinks = document.querySelectorAll(".site-nav a");
  const form = document.querySelector(".contact-form");
  const note = document.querySelector(".form-note");
  const backToTop = document.querySelector(".back-to-top");
  const promoScenes = Array.from(document.querySelectorAll(".promo-scene"));
  const promoDots = Array.from(document.querySelectorAll(".promo-timeline span"));

  if (toggle && header) {
    toggle.addEventListener("click", () => {
      const isOpen = header.classList.toggle("nav-open");
      toggle.setAttribute("aria-expanded", String(isOpen));
    });

    navLinks.forEach((link) => {
      link.addEventListener("click", () => {
        header.classList.remove("nav-open");
        toggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  if (form && note) {
    const submitButton = form.querySelector('button[type="submit"]');
    const localHosts = new Set(["localhost", "127.0.0.1"]);
    const apiBase = localHosts.has(window.location.hostname) && window.location.port !== "8000" ? "http://127.0.0.1:8000" : "";

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const formData = new FormData(form);
      const payload = {
        company: String(formData.get("company") || "").trim(),
        name: String(formData.get("name") || "").trim(),
        contact: String(formData.get("contact") || "").trim(),
        product: String(formData.get("product") || "").trim(),
        quantity: String(formData.get("quantity") || "").trim(),
        destination: String(formData.get("destination") || "").trim(),
        message: String(formData.get("message") || "").trim(),
        source_url: window.location.href,
      };

      note.classList.add("is-visible");
      note.classList.remove("is-error");

      if (!payload.name || !payload.contact || !payload.product || !payload.quantity) {
        note.textContent = "请填写联系人、手机/微信、采购品类和采购数量。";
        note.classList.add("is-error");
        note.scrollIntoView({ behavior: "smooth", block: "nearest" });
        return;
      }

      if (submitButton) {
        submitButton.disabled = true;
        submitButton.textContent = "正在提交...";
      }
      note.textContent = "正在提交采购需求...";

      try {
        const response = await fetch(`${apiBase}/api/public/leads`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (!response.ok) {
          const error = await response.json().catch(() => ({}));
          throw new Error(error.detail || "提交失败");
        }
        form.reset();
        note.textContent = "提交成功，我们已收到您的采购需求，业务人员会尽快联系您。";
      } catch (error) {
        note.textContent = "提交未成功，请直接拨打页面电话或添加微信咨询。";
        note.classList.add("is-error");
      } finally {
        if (submitButton) {
          submitButton.disabled = false;
          submitButton.textContent = "提交合作意向";
        }
      }
      note.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
  }

  if (backToTop) {
    const updateBackToTop = () => {
      backToTop.classList.toggle("is-visible", window.scrollY > 520);
    };

    window.addEventListener("scroll", updateBackToTop, { passive: true });
    updateBackToTop();

    backToTop.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  }

  if (promoScenes.length) {
    let activeScene = 0;
    window.setInterval(() => {
      promoScenes[activeScene].classList.remove("is-active");
      if (promoDots[activeScene]) {
        promoDots[activeScene].classList.remove("is-active");
      }

      activeScene = (activeScene + 1) % promoScenes.length;

      promoScenes[activeScene].classList.add("is-active");
      if (promoDots[activeScene]) {
        promoDots[activeScene].classList.add("is-active");
      }
    }, 5400);
  }
})();
