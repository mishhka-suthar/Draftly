(() => {
  // ../draftly/draftly/public/js/draftly.bundle.js
  (function() {
    if (!document.getElementById("draftly-style")) {
      const st = document.createElement("style");
      st.id = "draftly-style";
      st.textContent = `@font-face { font-family: "Playfair Display"; font-weight: 600; font-display: swap; src: url("/assets/draftly/fonts/PlayfairDisplay-600.ttf") format("truetype"); }
.btn.draftly-print-send {
	--ds-navy: #101a46; --ds-gold: #e3b54a;
	display: inline-flex; align-items: center; gap: 10px;
	height: 38px; padding: 0 22px 0 7px; margin-right: 6px; border: 0; border-radius: 999px;
	background: linear-gradient(135deg, #f9e2a0 0%, #e3b54a 50%, #c48e22 100%);
	background-size: 160% 100%; background-position: 0 0;
	color: var(--ds-navy); font-family: "Playfair Display", Georgia, serif; font-weight: 600;
	font-size: 15px; letter-spacing: 0.03em; line-height: 1; white-space: nowrap;
	box-shadow: 0 6px 16px rgba(160, 105, 8, 0.38), 0 1px 2px rgba(120, 82, 10, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.65);
	transition: transform 0.18s ease, box-shadow 0.18s ease, background-position 0.3s ease;
	animation: ds-glow 2.4s ease-out 0.4s 1;
}
.btn.draftly-print-send .ds-icon {
	display: inline-flex; width: 26px; height: 26px; align-items: center; justify-content: center; flex: none;
	border-radius: 50%; background: var(--ds-navy); color: var(--ds-gold);
	box-shadow: 0 2px 5px rgba(16, 26, 70, 0.45); transition: transform 0.25s ease;
}
.btn.draftly-print-send .ds-icon svg { width: 14px; height: 14px; }
.btn.draftly-print-send:hover, .btn.draftly-print-send:focus-visible {
	color: var(--ds-navy); background-position: 100% 0; transform: translateY(-2px);
	box-shadow: 0 10px 22px rgba(160, 105, 8, 0.45), 0 1px 2px rgba(120, 82, 10, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.7);
}
.btn.draftly-print-send:hover .ds-icon { transform: translateX(2px) rotate(-8deg); }
.btn.draftly-print-send:active { transform: translateY(0) scale(0.98); box-shadow: 0 1px 3px rgba(120, 82, 10, 0.5); }
.btn.draftly-print-send:focus-visible { outline: 2px solid var(--ds-navy); outline-offset: 2px; }
@keyframes ds-glow { 0% { box-shadow: 0 0 0 0 rgba(227, 181, 74, 0.7), 0 6px 16px rgba(160, 105, 8, 0.38); } 100% { box-shadow: 0 0 0 14px rgba(227, 181, 74, 0), 0 6px 16px rgba(160, 105, 8, 0.38); } }
@media (max-width: 575px) { .btn.draftly-print-send .ds-label { display: none; } .btn.draftly-print-send { padding: 0 7px; } }
@media (prefers-reduced-motion: reduce) {
	.btn.draftly-print-send, .btn.draftly-print-send .ds-icon { transition: none; animation: none; }
	.btn.draftly-print-send:hover, .btn.draftly-print-send:hover .ds-icon { transform: none; }
}
`;
      document.head.appendChild(st);
    }
    const ICON = '<span class="ds-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 2 11 13"/><path d="M22 2 15 22l-4-9-9-4 20-7z"/></svg></span>';
    function decorate(frm) {
      const label = __("Print & Send");
      const $b = frm.custom_buttons && frm.custom_buttons[label];
      if (!$b || !$b.length || $b.hasClass("draftly-print-send"))
        return;
      $b.addClass("draftly-print-send").attr("aria-label", __("Print and send this letter")).html(ICON + '<span class="ds-label">' + frappe.utils.escape_html(label) + "</span>");
    }
    frappe.ui.form.on("Letter", {
      refresh(frm) {
        setTimeout(() => decorate(frm), 0);
      }
    });
  })();
})();
//# sourceMappingURL=draftly.bundle.ZINTBLKB.js.map
