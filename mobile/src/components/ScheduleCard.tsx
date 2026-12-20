import { useRouter } from 'expo-router';
import { Text } from 'react-native';

import { formatDay } from '../lib/format';
import { N, useT } from '../lib/i18n';
import { useSession } from '../lib/session';
import { usePalette } from '../lib/theme';
import type { ScheduledCheck } from '../lib/types';
import { useLoader } from '../lib/useLoader';
import { Row, Section } from './list';

export const STATUS_LABEL: Record<ScheduledCheck['status'], string> = {
  overdue: N('Overdue'), due: N('Due now'), needs_birth_date: N('Add your date of birth'),
  upcoming: N('Upcoming'), done: N('Done'),
};

/** When a check is next due, in words. */
export function whenText(c: ScheduledCheck, t: (s: string, v?: Record<string, string | number>) => string): string {
  if (c.status === 'done') return c.last_done ? t('Done {date}', { date: formatDay(c.last_done) }) : t('Done');
  if (c.status === 'needs_birth_date') return t('From age {age}: add your date of birth to see when', { age: c.start_age ?? '' });
  if (c.status === 'upcoming' && c.due_on) return t('Due {date}', { date: formatDay(c.due_on) });
  if (c.status === 'overdue' && c.due_on) return t('Was due {date}', { date: formatDay(c.due_on) });
  return '';                                   // "Due now" is already the item's label
}

/** Home: the checks that are due, and the next one coming up. The whole list is on the schedule screen. */
export function ScheduleCard() {
  const { t, lang } = useT();
  const { api } = useSession();
  const router = useRouter();
  const c = usePalette();
  const { data } = useLoader(() => api.schedule(lang));
  if (!data || data.length === 0) return null;
  const now = data.filter((x) => x.status === 'due' || x.status === 'overdue' || x.status === 'needs_birth_date');
  const next = data.find((x) => x.status === 'upcoming');
  const shown = [...now.slice(0, 3), ...(next ? [next] : [])];
  return (
    <Section title={t('Your check-ups')}
             right={<Text onPress={() => router.push('/schedule')} style={{ color: c.accent, fontWeight: '600' }}>{t('See all')}</Text>}>
      {shown.map((x, i) => (
        <Row key={x.id} title={x.title} detail={[whenText(x, t), x.because].filter(Boolean).join(' · ')}
             eyebrow={<Text style={{ color: x.status === 'overdue' || x.status === 'due' ? c.level.high.fg : c.muted, fontSize: 12,
                                     fontWeight: '700' }}>{t(STATUS_LABEL[x.status])}</Text>}
             onPress={() => router.push('/schedule')} last={i === shown.length - 1} />
      ))}
    </Section>
  );
}
