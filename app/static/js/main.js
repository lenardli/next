// NextContact - Web Interface JavaScript

class NextContactApp {
    constructor() {
        this.currentConversationId = null;
        this.statusPollingInterval = null;
        this.conversationsOffset = 0;
        this.conversationsLimit = 10;
        
        this.init();
    }
    
    init() {
        this.bindEvents();
        this.loadInitialConversations();
        this.initializeTabs();
    }
    
    bindEvents() {
        // Upload form
        const uploadForm = document.getElementById('upload-form');
        if (uploadForm) {
            uploadForm.addEventListener('submit', this.handleUpload.bind(this));
        }
        
        // Load more button
        const loadMoreBtn = document.getElementById('load-more-btn');
        if (loadMoreBtn) {
            loadMoreBtn.addEventListener('click', this.loadMoreConversations.bind(this));
        }
        
        // Tab navigation
        document.addEventListener('click', (e) => {
            if (e.target.matches('.tab-btn')) {
                this.switchTab(e.target.dataset.tab);
            }
        });
        
        // Conversation actions
        document.addEventListener('click', (e) => {
            if (e.target.matches('.view-results')) {
                const conversationId = e.target.dataset.id;
                window.location.href = `/conversation/${conversationId}`;
            }
            
            if (e.target.matches('.start-analysis')) {
                const conversationId = e.target.dataset.id;
                this.startFullAnalysis(conversationId);
            }
        });
    }
    
    async handleUpload(e) {
        e.preventDefault();
        
        const form = e.target;
        const formData = new FormData(form);
        const uploadBtn = document.getElementById('upload-btn');
        const statusDiv = document.getElementById('upload-status');
        
        // Disable form
        uploadBtn.disabled = true;
        uploadBtn.textContent = '📤 Uploading...';
        
        try {
            const response = await fetch('/api/web/upload-url', {
                method: 'POST',
                body: formData
            });
            
            const data = await response.json();
            
            if (data.success) {
                const conversationData = data.data;
                this.currentConversationId = conversationData.conversation_id;
                
                // Show success message
                this.showStatus('✅ Upload successful! Starting transcription...', 'success');
                
                // Clear form
                form.reset();
                
                // Start processing display
                this.showProcessingSection();
                this.startStatusPolling();
                
                // Reload conversations list
                this.loadInitialConversations();
                
            } else {
                this.showStatus('❌ Upload failed: ' + data.error, 'error');
            }
            
        } catch (error) {
            this.showStatus('❌ Network error: ' + error.message, 'error');
        } finally {
            uploadBtn.disabled = false;
            uploadBtn.textContent = '📤 Upload & Analyze';
        }
    }
    
    showStatus(message, type) {
        const statusDiv = document.getElementById('upload-status');
        statusDiv.textContent = message;
        statusDiv.className = `status-message ${type}`;
        statusDiv.classList.remove('hidden');
        
        // Auto-hide after 5 seconds
        setTimeout(() => {
            statusDiv.classList.add('hidden');
        }, 5000);
    }
    
    showProcessingSection() {
        const section = document.getElementById('processing-section');
        section.classList.remove('hidden');
        
        // Reset all steps
        const steps = section.querySelectorAll('.step');
        steps.forEach(step => {
            step.classList.remove('active', 'completed');
        });
        
        // Activate first step
        document.getElementById('step-upload').classList.add('active');
        document.getElementById('upload-step-status').textContent = 'Processing...';
    }
    
    startStatusPolling() {
        if (this.statusPollingInterval) {
            clearInterval(this.statusPollingInterval);
        }
        
        this.statusPollingInterval = setInterval(() => {
            this.updateProcessingStatus();
        }, 3000); // Check every 3 seconds
    }
    
    async updateProcessingStatus() {
        if (!this.currentConversationId) return;
        
        try {
            const response = await fetch(`/api/status/${this.currentConversationId}`);
            const data = await response.json();
            
            if (data.success) {
                const status = data.data;
                this.updateProgressDisplay(status);
                
                // Check if completed
                if (status.stage === 'completed') {
                    this.onProcessingComplete();
                }
            }
            
        } catch (error) {
            console.error('Error checking status:', error);
        }
    }
    
    updateProgressDisplay(status) {
        const progressFill = document.getElementById('progress-fill');
        const progressText = document.getElementById('progress-text');
        
        const progressPercent = Math.round(status.progress * 100);
        progressFill.style.width = progressPercent + '%';
        progressText.textContent = progressPercent + '%';
        
        // Update step statuses
        this.updateStepStatus('upload', status.upload_status, 'File downloaded');
        this.updateStepStatus('transcription', status.transcription_status, 'Audio transcribed');
        this.updateStepStatus('analysis', status.analysis_status, 'Analysis complete');
        
        if (status.stage === 'completed') {
            this.updateStepStatus('complete', 'completed', 'All done!');
        }
    }
    
    updateStepStatus(stepName, status, completedText) {
        const step = document.getElementById(`step-${stepName}`);
        const statusElement = document.getElementById(`${stepName}-step-status`);
        
        // Reset classes
        step.classList.remove('active', 'completed');
        
        if (status === 'completed') {
            step.classList.add('completed');
            statusElement.textContent = completedText;
        } else if (status === 'in_progress' || status === 'pending') {
            step.classList.add('active');
            statusElement.textContent = status === 'in_progress' ? 'In progress...' : 'Waiting...';
        } else if (status === 'error') {
            statusElement.textContent = 'Error occurred';
        }
    }
    
    onProcessingComplete() {
        // Stop polling
        if (this.statusPollingInterval) {
            clearInterval(this.statusPollingInterval);
            this.statusPollingInterval = null;
        }
        
        // Show completion message
        this.showStatus('✅ Analysis completed! Loading results...', 'success');
        
        // Load results
        setTimeout(() => {
            this.loadResults();
        }, 2000);
        
        // Refresh conversations list
        this.loadInitialConversations();
    }
    
    async loadResults() {
        if (!this.currentConversationId) return;
        
        try {
            const response = await fetch(`/api/conversation/${this.currentConversationId}`);
            const data = await response.json();
            
            if (data.success) {
                this.displayResults(data.data);
            }
            
        } catch (error) {
            console.error('Error loading results:', error);
        }
    }
    
    displayResults(conversationData) {
        const resultsSection = document.getElementById('results-section');
        const resultsContent = document.getElementById('results-content');
        
        // Use template
        const template = document.getElementById('results-template');
        const resultsContainer = template.content.cloneNode(true);
        
        // Fill in transcription
        if (conversationData.transcription_text) {
            const transcriptionContent = resultsContainer.querySelector('.transcription-content');
            transcriptionContent.textContent = conversationData.transcription_text;
        }
        
        // Show results
        resultsContent.innerHTML = '';
        resultsContent.appendChild(resultsContainer);
        resultsSection.classList.remove('hidden');
        
        // Initialize tabs for results
        this.initializeTabs(resultsSection);
        
        // Add view full results button
        const viewFullBtn = document.createElement('button');
        viewFullBtn.className = 'btn btn-primary';
        viewFullBtn.innerHTML = '👁️ View Full Results';
        viewFullBtn.onclick = () => {
            window.location.href = `/conversation/${this.currentConversationId}`;
        };
        resultsContent.appendChild(viewFullBtn);
    }
    
    async loadInitialConversations() {
        this.conversationsOffset = 0;
        await this.loadConversations(true);
    }
    
    async loadMoreConversations() {
        this.conversationsOffset += this.conversationsLimit;
        await this.loadConversations(false);
    }
    
    async loadConversations(replace = false) {
        const conversationsList = document.getElementById('conversations-list');
        const loadMoreBtn = document.getElementById('load-more-btn');
        
        try {
            const response = await fetch(
                `/api/web/conversations?limit=${this.conversationsLimit}&offset=${this.conversationsOffset}`
            );
            const data = await response.json();
            
            if (data.success) {
                const conversations = data.data;
                
                if (replace) {
                    conversationsList.innerHTML = '';
                }
                
                if (conversations.length === 0 && replace) {
                    conversationsList.innerHTML = '<div class="loading">No conversations yet. Upload your first audio!</div>';
                    loadMoreBtn.classList.add('hidden');
                    return;
                }
                
                // Add conversations
                conversations.forEach(conv => {
                    const convElement = this.createConversationElement(conv);
                    conversationsList.appendChild(convElement);
                });
                
                // Show/hide load more button
                if (data.metadata.has_more) {
                    loadMoreBtn.classList.remove('hidden');
                } else {
                    loadMoreBtn.classList.add('hidden');
                }
                
            }
            
        } catch (error) {
            console.error('Error loading conversations:', error);
            if (replace) {
                conversationsList.innerHTML = '<div class="loading">Error loading conversations</div>';
            }
        }
    }
    
    createConversationElement(conversation) {
        const template = document.getElementById('conversation-item-template');
        const element = template.content.cloneNode(true);
        
        // Set data
        const item = element.querySelector('.conversation-item');
        item.dataset.id = conversation.id;
        
        element.querySelector('.conversation-id').textContent = conversation.id;
        element.querySelector('.conversation-status').textContent = conversation.status;
        element.querySelector('.conversation-status').className = `conversation-status status-badge status-${conversation.status}`;
        
        // Date
        if (conversation.created_at) {
            const date = new Date(conversation.created_at);
            element.querySelector('.conversation-date').textContent = date.toLocaleString();
        }
        
        // Duration
        if (conversation.duration_seconds) {
            element.querySelector('.conversation-duration').textContent = `${conversation.duration_seconds.toFixed(1)}s`;
        } else {
            element.querySelector('.conversation-duration').textContent = 'Duration unknown';
        }
        
        // Progress
        const progressFill = element.querySelector('.progress-fill');
        const progressPercentage = element.querySelector('.progress-percentage');
        const progressPercent = Math.round(conversation.progress * 100);
        
        progressFill.style.width = progressPercent + '%';
        progressPercentage.textContent = progressPercent + '%';
        
        // Actions
        element.querySelector('.view-results').dataset.id = conversation.id;
        element.querySelector('.start-analysis').dataset.id = conversation.id;
        
        // Hide/show buttons based on status
        if (conversation.status === 'completed' || conversation.has_analysis) {
            element.querySelector('.start-analysis').style.display = 'none';
        } else {
            element.querySelector('.view-results').style.display = 'none';
        }
        
        return element;
    }
    
    async startFullAnalysis(conversationId) {
        if (!confirm('Start full analysis (transcription + AI analysis)?')) {
            return;
        }
        
        try {
            const response = await fetch(`/api/transcribe/${conversationId}`, {
                method: 'POST'
            });
            const data = await response.json();
            
            if (data.success) {
                alert('Analysis started! Check back in a few minutes.');
                this.loadInitialConversations();
            } else {
                alert('Error starting analysis: ' + data.error);
            }
            
        } catch (error) {
            alert('Network error: ' + error.message);
        }
    }
    
    initializeTabs(container = document) {
        const tabBtns = container.querySelectorAll('.tab-btn');
        tabBtns.forEach(btn => {
            btn.addEventListener('click', () => {
                this.switchTab(btn.dataset.tab, container);
            });
        });
    }
    
    switchTab(tabName, container = document) {
        // Remove active class from all tabs and panes in container
        const tabBtns = container.querySelectorAll('.tab-btn');
        const tabPanes = container.querySelectorAll('.tab-pane');
        
        tabBtns.forEach(btn => btn.classList.remove('active'));
        tabPanes.forEach(pane => pane.classList.remove('active'));
        
        // Activate selected tab and pane
        const activeBtn = container.querySelector(`[data-tab="${tabName}"]`);
        const activePane = container.querySelector(`#${tabName}-tab`);
        
        if (activeBtn) activeBtn.classList.add('active');
        if (activePane) activePane.classList.add('active');
    }
}

// Initialize app when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.nextContactApp = new NextContactApp();
});

// Global helper functions for templates
function initializeTabs() {
    if (window.nextContactApp) {
        window.nextContactApp.initializeTabs();
    }
}