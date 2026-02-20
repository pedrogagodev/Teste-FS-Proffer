import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '#/components/ui/tooltip'
import { Info } from 'lucide-react'

interface StatsCardProps {
  label: string;
  value: string;
  isHighlighted?: boolean;
  tooltip?: string;
}

export function StatsCard({ label, value, isHighlighted = false, tooltip }: StatsCardProps) {
  return (
    <div className="bg-white rounded-lg border border-gray-100 shadow-sm px-4 py-3">
      <div className="flex items-center gap-1 mb-1">
        <p className="text-xs text-gray-500 uppercase tracking-wide">{label}</p>
        {tooltip && (
          <Tooltip>
            <TooltipTrigger asChild>
              <Info className="w-3 h-3 text-gray-400 cursor-help" />
            </TooltipTrigger>
            <TooltipContent side="top">
              <p className="max-w-xs text-sm">{tooltip}</p>
            </TooltipContent>
          </Tooltip>
        )}
      </div>
      <p className={`text-2xl font-medium ${isHighlighted ? 'text-[#82cb15]' : 'text-gray-900'}`}>
        {value}
      </p>
    </div>
  );
}
