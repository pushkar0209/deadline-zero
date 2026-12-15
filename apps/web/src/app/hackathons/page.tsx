import { OpportunityExplorer } from "@/components/opportunity-explorer";

export default function HackathonsHubPage() {
  return (
    <OpportunityExplorer
      title="Hackathon & Competition Hub"
      breadcrumb="Hackathons"
      defaultCategory="hackathons"
      hideCategorySelect
    />
  );
}
