import { IconCheck, IconChevronDown, IconWorld } from "@tabler/icons-react";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLocale, SUPPORTED_LOCALES, writeStoredLocale, type AppLocale } from "../../i18n/locales";
import { Menu, MenuItem } from "../../ui/mui";

export function LanguageSelector({ compact = false }: { compact?: boolean }) {
  const { i18n, t } = useTranslation();
  const menuId = useId();
  const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null);
  const isOpen = Boolean(anchorEl);
  const currentLocale = normalizeLocale(i18n.language);
  const currentLabel =
    SUPPORTED_LOCALES.find((locale) => locale.value === currentLocale)?.label ?? SUPPORTED_LOCALES[0].label;
  const ariaLabel = `${t("common.language")} ${currentLabel}`;

  async function selectLocale(locale: AppLocale) {
    writeStoredLocale(locale);
    await i18n.changeLanguage(locale);
    setAnchorEl(null);
  }

  return (
    <>
      <button
        aria-controls={isOpen ? menuId : undefined}
        aria-expanded={isOpen}
        aria-haspopup="menu"
        aria-label={ariaLabel}
        data-testid="header-language-button"
        className="ide-button ide-language"
        data-compact={compact}
        onClick={(event) => setAnchorEl(event.currentTarget)}
        title={ariaLabel}
        type="button"
      >
        <IconWorld aria-hidden size={16} />
        <span lang={currentLocale}>{currentLabel}</span>
        <IconChevronDown aria-hidden size={12} />
      </button>
      <Menu
        anchorEl={anchorEl}
        open={isOpen}
        onClose={() => setAnchorEl(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
        transformOrigin={{ vertical: "top", horizontal: "right" }}
        marginThreshold={8}
        slotProps={{
          list: { id: menuId, "aria-label": t("common.language"), disablePadding: true },
          paper: { className: "ide-language-menu" },
        }}
      >
        {SUPPORTED_LOCALES.map((locale) => (
          <MenuItem
            key={locale.value}
            lang={locale.value}
            aria-current={locale.value === currentLocale ? "true" : undefined}
            selected={locale.value === currentLocale}
            onClick={() => void selectLocale(locale.value)}
          >
            {locale.label}
            {locale.value === currentLocale && <IconCheck aria-hidden size={15} />}
          </MenuItem>
        ))}
      </Menu>
    </>
  );
}
