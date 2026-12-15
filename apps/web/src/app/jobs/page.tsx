import { OpportunityExplorer } from "@/components/opportunity-explorer";

export default function JobsHubPage() {
  return (
    <OpportunityExplorer
      title="Jobs & Placement Hub"
      breadcrumb="Jobs"
      defaultCategory="full-time-jobs"
      hideCategorySelect
    />
  );
}
