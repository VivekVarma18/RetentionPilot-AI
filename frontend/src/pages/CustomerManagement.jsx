import React from 'react';
import PlaceholderPage from '../components/common/PlaceholderPage';
import { Users } from 'lucide-react';
export default function CustomerManagement() {
  return (
    <PlaceholderPage
      title="Customer Management"
      Icon={Users}
      description="A centralised directory for viewing, searching, and managing individual customer accounts with full firmographic and behavioral profiles."
      plannedFeatures={[
        'Full customer account directory with search and advanced filters',
        'Individual account profile pages with churn risk and revenue history',
        'Account activity timeline and engagement metrics',
        'Manual notes and tagging for retention teams',
        'Export to CSV / PDF',
      ]}
      phase="Phase 2"
    />
  );
}
