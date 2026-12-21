import { router } from 'expo-router';
import { useState } from 'react';
import { Text, View } from 'react-native';

import { STATUS_LABEL, whenText } from '../components/ScheduleCard';
import { Banner, Body, Button, Card, ErrorText, Field, H2, Loading, Screen, styles } from '../components/ui';
import { useT } from '../lib/i18n';
import { useSession } from '../lib/session';
import { usePalette } from '../lib/theme';
import { useLoader } from '../lib/useLoader';

const isoDay = (d: Date) => d.toISOString().slice(0, 10);

/** The check-up schedule (fhg/schedule.py): each check the action items call for, when it's due, and why. */
export default function ScheduleScreen() {
  const { t, lang } = useT();
  const { api } = useSession();
  const c = usePalette();
  const { data, error, refreshing, reload, setData } = useLoader(() => api.schedule(lang));
  const [editing, setEditing] = useState<{ id: string; date: string } | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  if (!data) return <Screen>{error ? <ErrorText>{error}</ErrorText> : <Loading />}</Screen>;
  const save = async (id: string, body: { done_on?: string; forget?: boolean }) => {
    setActionError(null);
    try { setData(await api.scheduleDone(id, body, lang)); setEditing(null); }
    catch (e) { setActionError(e instanceof Error ? e.message : String(e)); }
  };

  return (
    <Screen refreshing={refreshing} onRefresh={reload}>
      <Body muted>{t('The checks your family history calls for, and when each is due. Dates update from your lab results, completed bookings, or when you tell us you had one.')}</Body>
      <ErrorText>{actionError}</ErrorText>
      {data.length === 0 && <Banner>{t('Nothing scheduled. Checks appear here when your family history calls for them.')}</Banner>}
      {data.map((x) => (
        <Card key={x.id}>
          <Text style={{ color: x.status === 'overdue' || x.status === 'due' ? c.level.high.fg : c.muted, fontSize: 12, fontWeight: '700' }}>
            {t(STATUS_LABEL[x.status])}
          </Text>
          <H2>{x.title}</H2>
          {whenText(x, t) ? <Body>{whenText(x, t)}</Body> : null}
          <Body muted style={{ fontSize: 14 }}>{t('Because: {item}', { item: x.because })}</Body>
          {x.every_months ? (
            <Body muted style={{ fontSize: 14 }}>
              {x.every_months % 12 === 0 ? t('Every {n} years', { n: x.every_months / 12 }) : t('Every {n} months', { n: x.every_months })}
            </Body>
          ) : null}
          {x.last_done && <Body muted style={{ fontSize: 14 }}>{t('Last done: {how}', { how: x.last_done_how ?? '' })}</Body>}
          {editing?.id === x.id ? (
            <View style={{ gap: 8, marginTop: 8 }}>
              <Field label={t('When was it done? (YYYY-MM-DD)')} value={editing.date}
                     onChangeText={(v) => setEditing({ id: x.id, date: v })} />
              <View style={styles.row}>
                <Button title={t('Save')} variant="primary" disabled={!/^\d{4}-\d{2}-\d{2}$/.test(editing.date)}
                        onPress={() => save(x.id, { done_on: editing.date })} />
                <Button title={t('Cancel')} onPress={() => setEditing(null)} />
              </View>
            </View>
          ) : (
            <View style={[styles.row, { marginTop: 8 }]}>
              {x.status !== 'done' && x.tests.length > 0 && (
                <Button title={t('Book a test')} variant="primary"
                        onPress={() => router.push({ pathname: '/insight/[id]', params: { id: x.rule_id } })} />
              )}
              <Button title={t('I had it done')} onPress={() => setEditing({ id: x.id, date: isoDay(new Date()) })} />
              {x.last_done_how && x.last_done && (
                <Button title={t('Undo')} onPress={() => save(x.id, { forget: true })} />
              )}
            </View>
          )}
        </Card>
      ))}
    </Screen>
  );
}
