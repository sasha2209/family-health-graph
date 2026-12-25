import { Redirect, useLocalSearchParams } from 'expo-router';

import { setPendingChannel } from '../../lib/channel';
import { useSession } from '../../lib/session';

/**
 * Opened from a pilot channel's join link (https://<domain>/j/TAG, or its QR code). Notes the channel, then shows
 * the usual welcome. Someone already signed in just goes home: they're counted where they first came from.
 */
export default function ViaChannel() {
  const { tag } = useLocalSearchParams<{ tag: string }>();
  const { token } = useSession();
  if (tag && !token) setPendingChannel(String(tag));
  return <Redirect href={token ? '/' : '/welcome'} />;
}
