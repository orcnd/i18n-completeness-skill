import Link from 'next/link';
import {useTranslations} from 'next-intl';

export function Nav() {
  const t = useTranslations('nav');
  return (
    <nav>
      <Link href="/">{t('home')}</Link>
      <Link href="/pricing">{t('pricing')}</Link>
      <Link href="/docs">{t('docs')}</Link>
      <Link href="/login">{t('signIn')}</Link>
    </nav>
  );
}
