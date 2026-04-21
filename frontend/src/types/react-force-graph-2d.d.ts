declare module 'react-force-graph-2d' {
  import { Component } from 'react';

  interface ForceGraph2DProps {
    graphData?: { nodes: any[]; links: any[] };
    nodeLabel?: string | ((node: any) => string);
    nodeVal?: string | ((node: any) => number);
    linkSource?: string;
    linkTarget?: string;
    width?: number;
    height?: number;
    onNodeClick?: (node: any, event: MouseEvent) => void;
    nodeCanvasObject?: (node: any, ctx: CanvasRenderingContext2D, globalScale: number) => void;
    nodeColor?: string | ((node: any) => string);
    linkColor?: string | ((link: any) => string);
    backgroundColor?: string;
    [key: string]: any;
  }

  class ForceGraph2D extends Component<ForceGraph2DProps> {}

  export default ForceGraph2D;
}
