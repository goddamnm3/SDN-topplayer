/**
 * A very simple Line Chart implementation using HTML5 Canvas
 * No external dependencies.
 */
class SimpleLineChart {
    constructor(canvasId, label, color) {
        this.canvas = document.getElementById(canvasId);
        this.ctx = this.canvas.getContext('2d');
        this.data = [];
        this.maxDataPoints = 50;
        this.label = label;
        this.color = color;
        
        // Handle high DPI
        this.dpr = window.devicePixelRatio || 1;
        this.rect = this.canvas.getBoundingClientRect();
        this.canvas.width = this.rect.width * this.dpr;
        this.canvas.height = this.rect.height * this.dpr;
        this.ctx.scale(this.dpr, this.dpr);
    }

    addData(value) {
        this.data.push(value);
        if (this.data.length > this.maxDataPoints) {
            this.data.shift();
        }
        this.draw();
    }

    draw() {
        const width = this.rect.width;
        const height = this.rect.height;
        const padding = 20;
        
        this.ctx.clearRect(0, 0, width, height);
        
        // Draw Label
        this.ctx.fillStyle = '#666';
        this.ctx.font = '12px Arial';
        this.ctx.fillText(this.label, 10, 15);
        
        if (this.data.length < 2) return;

        // Find min/max for scaling
        let min = Math.min(...this.data);
        let max = Math.max(...this.data);
        if (min === max) { max += 1; min -= 1; }
        const range = max - min;

        this.ctx.beginPath();
        this.ctx.strokeStyle = this.color;
        this.ctx.lineWidth = 2;

        const stepX = (width - padding * 2) / (this.maxDataPoints - 1);

        this.data.forEach((val, index) => {
            const x = padding + index * stepX;
            // Invert Y (canvas 0 is top)
            const normalizedY = (val - min) / range;
            const y = height - padding - (normalizedY * (height - padding * 2));
            
            if (index === 0) {
                this.ctx.moveTo(x, y);
            } else {
                this.ctx.lineTo(x, y);
            }
        });

        this.ctx.stroke();
        
        // Draw current value
        const lastVal = this.data[this.data.length - 1];
        this.ctx.fillStyle = this.color;
        this.ctx.fillText(lastVal.toFixed(2), width - 50, 15);
    }
}
