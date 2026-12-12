/**
 * FocusLoop Chart.js Visualizations
 * Simple, minimal warm palette matching style.css:
 * Cream (#F5EFE6 / #FBF8F3), Deep Burgundy (#722F37), Warm Latte (#7E6B5D)
 */

const FocusCharts = {
  colors: {
    burgundy: '#722F37',
    burgundyHover: '#5A232A',
    latte: '#7E6B5D',
    latteSubtle: '#B5A393',
    cream: '#FBF8F3',
    mocha: '#F5EFE6',
    caramel: '#A66328',
    charcoalTaupe: '#5A4D46',
    sage: '#3B6E4C',
    cardBg: '#FBF8F3',
    border: 'rgba(35, 27, 24, 0.14)',
    grid: 'rgba(35, 27, 24, 0.07)',
    tooltipBg: '#231B18',
    textPrimary: '#231B18',
    textMuted: '#7C6E65'
  },

  // Common Tooltip Configuration
  getTooltipOptions() {
    return {
      backgroundColor: this.colors.tooltipBg,
      titleColor: this.colors.cream,
      bodyColor: this.colors.mocha,
      borderColor: 'rgba(114, 47, 55, 0.35)',
      borderWidth: 1,
      padding: 12,
      boxPadding: 6,
      cornerRadius: 8,
      titleFont: { family: '-apple-system, Inter, sans-serif', size: 12, weight: '600' },
      bodyFont: { family: 'JetBrains Mono, Consolas, monospace', size: 11 }
    };
  },

  /**
   * Initializes the Distraction Breakdown Doughnut Chart
   * @param {string} canvasId 
   * @param {Object} percentages - { 'Social Media': X, 'Messaging': Y, 'Entertainment': Z, 'Others': W }
   */
  initDistractionDoughnut(canvasId, percentages) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !window.Chart) return null;

    const labels = ['Social Media', 'Messaging', 'Entertainment', 'Others'];
    const dataValues = labels.map(function(l) { return percentages[l] || 0; });

    // Palette aligned with CSS category badges & bars:
    // Social Media (Burgundy), Messaging (Warm Amber), Entertainment (Warm Latte), Others (Muted Taupe)
    const bgColors = [
      '#722F37', // Social Media
      '#A66328', // Messaging
      '#B5A393', // Entertainment
      '#7C6E65'  // Others
    ];

    const ctx = canvas.getContext('2d');
    return new Chart(ctx, {
      type: 'doughnut',
      data: {
        labels: labels,
        datasets: [{
          data: dataValues,
          backgroundColor: bgColors,
          borderColor: this.colors.cardBg,
          borderWidth: 3,
          hoverOffset: 6
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '72%',
        plugins: {
          legend: {
            position: 'bottom',
            labels: {
              color: this.colors.textMuted,
              font: { family: '-apple-system, Inter, sans-serif', size: 12 },
              padding: 16,
              usePointStyle: true,
              pointStyle: 'circle'
            }
          },
          tooltip: {
            ...this.getTooltipOptions(),
            callbacks: {
              label: function(context) {
                return ' ' + context.label + ': ' + context.raw + '%';
              }
            }
          }
        }
      }
    });
  },

  /**
   * Initializes the Weekly Progress Bar Chart (Mon-Sun Study Consistency)
   * @param {string} canvasId 
   * @param {Object} weeklyData - { days: [...], study_minutes: [...], distractions: [...] }
   */
  initWeeklyProgressBar(canvasId, weeklyData) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !window.Chart) return null;

    const ctx = canvas.getContext('2d');

    return new Chart(ctx, {
      type: 'bar',
      data: {
        labels: weeklyData.days || ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
        datasets: [
          {
            label: 'Study Time (minutes)',
            data: weeklyData.study_minutes || [0, 0, 0, 0, 0, 0, 0],
            backgroundColor: this.colors.burgundy,
            hoverBackgroundColor: this.colors.burgundyHover,
            borderRadius: 4,
            borderSkipped: false,
            maxBarThickness: 32,
            order: 2
          },
          {
            label: 'Distractions Logged',
            data: weeklyData.distractions || [0, 0, 0, 0, 0, 0, 0],
            type: 'line',
            borderColor: this.colors.latte,
            backgroundColor: 'rgba(126, 107, 93, 0.12)',
            pointBackgroundColor: this.colors.cream,
            pointBorderColor: this.colors.burgundy,
            pointBorderWidth: 2,
            pointRadius: 4,
            pointHoverRadius: 6,
            tension: 0.3,
            yAxisID: 'y1',
            order: 1
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: {
          mode: 'index',
          intersect: false
        },
        scales: {
          x: {
            grid: {
              display: false
            },
            ticks: {
              color: this.colors.textMuted,
              font: { family: 'JetBrains Mono, Consolas, monospace', size: 11.5 }
            }
          },
          y: {
            type: 'linear',
            display: true,
            position: 'left',
            title: {
              display: true,
              text: 'Study Minutes',
              color: this.colors.textMuted,
              font: { size: 11 }
            },
            grid: {
              color: this.colors.grid
            },
            ticks: {
              color: this.colors.textMuted,
              font: { family: 'JetBrains Mono, Consolas, monospace', size: 11 }
            }
          },
          y1: {
            type: 'linear',
            display: true,
            position: 'right',
            title: {
              display: true,
              text: 'Distractions',
              color: this.colors.latte,
              font: { size: 11 }
            },
            grid: {
              drawOnChartArea: false
            },
            ticks: {
              color: this.colors.latte,
              stepSize: 1,
              font: { family: 'JetBrains Mono, Consolas, monospace', size: 11 }
            }
          }
        },
        plugins: {
          legend: {
            position: 'top',
            align: 'end',
            labels: {
              color: this.colors.textMuted,
              font: { family: '-apple-system, Inter, sans-serif', size: 11.5 },
              usePointStyle: true,
              pointStyle: 'circle'
            }
          },
          tooltip: {
            ...this.getTooltipOptions(),
            callbacks: {
              label: function(context) {
                if (context.dataset.type === 'line') {
                  return ' Distractions: ' + context.raw;
                }
                const hrs = Math.floor(context.raw / 60);
                const mins = context.raw % 60;
                const formatted = hrs > 0 ? hrs + 'h ' + mins + 'm' : mins + 'm';
                return ' Focus: ' + formatted + ' (' + context.raw + ' mins)';
              }
            }
          }
        }
      }
    });
  },

  /**
   * Initializes Screen-Time Breakdown Chart
   */
  initScreenTimeBar(canvasId, categoryData) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !window.Chart) return null;

    const labels = Object.keys(categoryData);
    const values = Object.values(categoryData);

    const ctx = canvas.getContext('2d');
    return new Chart(ctx, {
      type: 'bar',
      data: {
        labels: labels,
        datasets: [{
          label: 'Total Hours',
          data: values,
          backgroundColor: this.colors.latte,
          hoverBackgroundColor: this.colors.burgundy,
          borderRadius: 4,
          maxBarThickness: 24
        }]
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: {
            grid: { color: this.colors.grid },
            ticks: { color: this.colors.textMuted, font: { family: 'JetBrains Mono, Consolas, monospace', size: 11 } }
          },
          y: {
            grid: { display: false },
            ticks: { color: this.colors.textMuted, font: { size: 11.5 } }
          }
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            ...this.getTooltipOptions(),
            callbacks: {
              label: function(ctx) { return ' ' + ctx.raw + ' hours'; }
            }
          }
        }
      }
    });
  }
};
