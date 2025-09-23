import streamlit as st
from Gcallender.calender_reminder import shedule_reminders
from datetime import datetime, timedelta
from firebase import insert_task, get_all_tasks, deactivate, init_firebase
import plotly.express as px
import pandas as pd
import time

# Initialize database only once per session
if "db_initialized" not in st.session_state:
    try:
        init_firebase()
        st.session_state["db_initialized"] = True
    except Exception as e:
        st.error(f"Failed to initialize database: {e}")
        st.stop()

st.set_page_config(
    layout="wide", 
    page_title="Spaced Repetition System", 
    initial_sidebar_state="collapsed",
    page_icon="🧠"
)

# Custom CSS for better styling
st.markdown("""
<style>
.main-header {
    text-align: center;
    color: #1f77b4;
    margin-bottom: 2rem;
}
.task-card {
    border: 1px solid #ddd;
    border-radius: 8px;
    padding: 1rem;
    margin: 0.5rem 0;
    background-color: #f9f9f9;
}
.metric-card {
    text-align: center;
    padding: 1rem;
    border-radius: 8px;
    background: linear-gradient(45deg, #667eea 0%, #764ba2 100%);
    color: white;
}
.success-message {
    background-color: #d4edda;
    border: 1px solid #c3e6cb;
    color: #155724;
    padding: 1rem;
    border-radius: 8px;
    margin: 1rem 0;
}
</style>
""", unsafe_allow_html=True)

st.markdown('<h1 class="main-header">🧠 Advanced Spaced Repetition Task Manager</h1>', unsafe_allow_html=True)

# Sidebar for settings and filters
st.sidebar.header("⚙️ Settings & Filters")

# Filter options
filter_by_pattern = st.sidebar.selectbox(
    "Filter by Pattern",
    ["All", "Beginner", "Intermediate", "Aggressive", "Long Rep", "Custom"]
)

# Sort options
sort_by = st.sidebar.selectbox(
    "Sort by",
    ["Date Created (Newest)", "Date Created (Oldest)", "Task Name", "Interval Count"]
)

# Interval patterns with descriptions
interval_options = {
    "Beginner (1, 3, 7, 16, 30 days)": {
        "intervals": [1, 3, 7, 16, 30],
        "description": "Gentle learning curve for new concepts",
        "best_for": "Complex topics, beginners"
    },
    "Intermediate (1, 2, 4, 8, 15 days)": {
        "intervals": [1, 2, 4, 8, 15],
        "description": "Balanced approach for regular review",
        "best_for": "General learning, skill building"
    },
    "Aggressive (1, 2, 3, 5, 7 days)": {
        "intervals": [1, 2, 3, 5, 7],
        "description": "Intensive repetition for quick mastery",
        "best_for": "Exam preparation, urgent topics"
    },
    "Long Rep (7, 16, 30 days)": {
        "intervals": [7, 16, 30],
        "description": "Extended intervals for maintenance",
        "best_for": "Learned concepts, periodic review"
    },
    "Custom": {
        "intervals": None,
        "description": "Define your own interval pattern",
        "best_for": "Specific learning requirements"
    }
}

# Add new task section
st.header("➕ Add New Learning Task")

with st.expander("📚 Quick Start Guide", expanded=False):
    st.markdown("""
    **How to use this system effectively:**
    1. **Be specific** - Instead of "Learn Python", use "Practice Python list comprehensions"
    2. **Choose the right pattern** - Beginner for new concepts, Aggressive for exams
    3. **Review actively** - Don't just read, engage with the material
    4. **Track progress** - Use the statistics to monitor your learning
    """)

with st.form("add_task_form"):
    col1, col2 = st.columns([3, 1])
    
    with col1:
        task_input = st.text_area(
            "Task Description", 
            placeholder="e.g., Review machine learning algorithms (decision trees, random forest)",
            help="Be specific about what you want to review",
            height=100
        )
    
    with col2:
        priority = st.selectbox(
            "Priority Level",
            ["High", "Medium", "Low"],
            index=1
        )
        
        category = st.selectbox(
            "Category",
            ["Programming", "Mathematics", "Science", "Language", "General", "Other"]
        )
    
    selected_pattern = st.selectbox(
        "Choose interval pattern", 
        list(interval_options.keys()),
        help="Select based on the complexity and urgency of the topic"
    )
    
    # Show pattern info
    if selected_pattern != "Custom":
        pattern_info = interval_options[selected_pattern]
        st.info(f"**{pattern_info['description']}** - Best for: {pattern_info['best_for']}")
    
    if selected_pattern == "Custom":
        custom_intervals = st.text_input(
            "Custom intervals (comma-separated days)",
            placeholder="1,2,4,7,14,21",
            help="Enter days separated by commas (e.g., 1,3,7,14)"
        )
        
        if custom_intervals:
            try:
                intervals_preview = [int(x.strip()) for x in custom_intervals.split(',')]
                st.info(f"Preview: Reminders on days {', '.join(map(str, intervals_preview))}")
            except:
                st.warning("Invalid format. Use comma-separated numbers.")
    
    # Advanced options
    with st.expander("🔧 Advanced Options"):
        start_delay = st.number_input(
            "Start delay (days)",
            min_value=0,
            max_value=30,
            value=0,
            help="Delay before first reminder (0 = start today)"
        )
        
        reminder_time = st.time_input(
            "Reminder time",
            value=datetime.strptime("09:00", "%H:%M").time(),
            help="Time of day for reminders"
        )
    
    submitted = st.form_submit_button("🚀 Add Task", use_container_width=True)
    
    if submitted:
        if not task_input.strip():
            st.error("Please enter a task description")
        else:
            try:
                # Get intervals
                if selected_pattern == "Custom":
                    if not custom_intervals:
                        st.error("Please enter custom intervals")
                        st.stop()
                    intervals = [int(x.strip()) for x in custom_intervals.split(',')]
                else:
                    intervals = interval_options[selected_pattern]["intervals"]
                
                # Adjust intervals for start delay
                if start_delay > 0:
                    intervals = [interval + start_delay for interval in intervals]
                
                # Create enhanced task data
                enhanced_task_data = {
                    "task_name": task_input.strip(),
                    "intervals": intervals,
                    "priority": priority,
                    "category": category,
                    "pattern": selected_pattern,
                    "reminder_time": reminder_time.strftime("%H:%M")
                }
                
                # Insert task into database
                with st.spinner("Creating task and scheduling reminders..."):
                    task_id = insert_task(enhanced_task_data)
                    
                    # Schedule reminders
                    scheduled_times = shedule_reminders(task_input.strip(), intervals)
                
                st.markdown(f"""
                <div class="success-message">
                    <strong>✅ Task added successfully!</strong><br>
                    📅 Reminders scheduled for: {', '.join(scheduled_times)}<br>
                    🏷️ Category: {category} | Priority: {priority}
                </div>
                """, unsafe_allow_html=True)
                
                # Auto-refresh after 2 seconds
                time.sleep(2)
                # st.rerun()
                
            except ValueError as e:
                st.error(f"Invalid interval format: {e}")
            except Exception as e:
                st.error(f"Error adding task: {e}")

# Display current tasks
st.header("📋 Your Learning Tasks")

try:
    tasks = get_all_tasks()
except Exception as e:
    st.error(f"Error loading tasks: {e}")
    tasks = {}

if tasks:
    # Apply filters and sorting
    filtered_tasks = {}
    for task_id, details in tasks.items():
        # Filter by pattern (if specific pattern selected)
        if filter_by_pattern != "All":
            pattern = details.get('pattern', 'Unknown')
            if filter_by_pattern.lower() not in pattern.lower():
                continue
        filtered_tasks[task_id] = details
    
    # Sort tasks
    if sort_by == "Date Created (Newest)":
        filtered_tasks = dict(sorted(filtered_tasks.items(), 
                                   key=lambda x: x[1].get('date_created', ''), reverse=True))
    elif sort_by == "Date Created (Oldest)":
        filtered_tasks = dict(sorted(filtered_tasks.items(), 
                                   key=lambda x: x[1].get('date_created', '')))
    elif sort_by == "Task Name":
        filtered_tasks = dict(sorted(filtered_tasks.items(), 
                                   key=lambda x: x[1].get('task_name', '').lower()))
    elif sort_by == "Interval Count":
        filtered_tasks = dict(sorted(filtered_tasks.items(), 
                                   key=lambda x: len(x[1].get('intervals', [])), reverse=True))
    
    # Display tasks in a more organized way
    for i, (task_id, details) in enumerate(filtered_tasks.items()):
        with st.container():
            col1, col2, col3, col4 = st.columns([4, 2, 2, 1])
            
            with col1:
                priority_emoji = {"High": "🔴", "Medium": "🟡", "Low": "🟢"}
                priority_color = details.get('priority', 'Medium')
                
                st.markdown(f"{priority_emoji.get(priority_color, '⚪')} **{details['task_name']}**")
                
                created_date = datetime.fromisoformat(details['date_created']).strftime("%Y-%m-%d %H:%M")
                category = details.get('category', 'General')
                st.caption(f"📅 Created: {created_date} | 🏷️ {category}")
            
            with col2:
                if details['intervals']:
                    interval_text = ", ".join(map(str, sorted(details['intervals'])))
                    st.markdown(f"⏰ **{len(details['intervals'])} reminders**")
                    st.caption(f"Days: {interval_text}")
                else:
                    st.markdown("❌ **No intervals**")
            
            with col3:
                pattern = details.get('pattern', 'Unknown')
                priority = details.get('priority', 'Medium')
                st.markdown(f"📊 **{pattern.split(' (')[0]}**")
                st.caption(f"Priority: {priority}")
            
            with col4:
                col4a, col4b = st.columns(2)
                with col4a:
                    if st.button("📝", key=f"edit_{task_id}", help="Edit task"):
                        st.info("Edit functionality coming soon!")
                
                with col4b:
                    if st.button("🗑️", key=f"delete_{task_id}", help="Delete task"):
                        try:
                            deactivate(task_id)
                            st.success(f"Task deleted!")
                            time.sleep(1)
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error deleting task: {e}")
            
            st.divider()
else:
    st.info("No tasks yet. Add your first learning task above! ⬆️")

# Enhanced Statistics
st.header("📊 Learning Analytics")

if tasks:
    # Basic metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Active Tasks", len(tasks))
    
    with col2:
        total_reminders = sum(len(task['intervals']) for task in tasks.values())
        st.metric("Total Reminders", total_reminders)
    
    with col3:
        avg_intervals = total_reminders / len(tasks) if tasks else 0
        st.metric("Avg Intervals/Task", f"{avg_intervals:.1f}")
    
    with col4:
        high_priority_count = sum(1 for task in tasks.values() if task.get('priority') == 'High')
        st.metric("High Priority", high_priority_count)
    
    # Detailed analytics
    col1, col2 = st.columns(2)
    
    with col1:
        # Category distribution
        categories = [task.get('category', 'Other') for task in tasks.values()]
        category_counts = pd.Series(categories).value_counts()
        
        if not category_counts.empty:
            fig_category = px.pie(
                values=category_counts.values,
                names=category_counts.index,
                title="Tasks by Category"
            )
            st.plotly_chart(fig_category, use_container_width=True)
    
    with col2:
        # Pattern distribution
        patterns = [task.get('pattern', 'Unknown').split(' (')[0] for task in tasks.values()]
        pattern_counts = pd.Series(patterns).value_counts()
        
        if not pattern_counts.empty:
            fig_pattern = px.bar(
                x=pattern_counts.index,
                y=pattern_counts.values,
                title="Learning Patterns Used"
            )
            st.plotly_chart(fig_pattern, use_container_width=True)
    
    # Timeline view
    st.subheader("📅 Upcoming Reviews")
    upcoming_reviews = []
    
    for task_id, task in tasks.items():
        task_created = datetime.fromisoformat(task['date_created'])
        for interval in task.get('intervals', []):
            review_date = task_created + timedelta(days=interval)
            upcoming_reviews.append({
                'Task': task['task_name'][:50] + ('...' if len(task['task_name']) > 50 else ''),
                'Review Date': review_date.strftime('%Y-%m-%d'),
                'Days from Creation': interval,
                'Category': task.get('category', 'General'),
                'Priority': task.get('priority', 'Medium')
            })
    
    if upcoming_reviews:
        df_reviews = pd.DataFrame(upcoming_reviews)
        df_reviews = df_reviews.sort_values('Review Date')
        
        # Show only next 10 reviews
        st.dataframe(df_reviews.head(10), use_container_width=True)
        
        if len(df_reviews) > 10:
            st.caption(f"Showing next 10 of {len(df_reviews)} total scheduled reviews")

# Enhanced Instructions
with st.expander("ℹ️ Complete Guide to Spaced Repetition"):
    st.markdown("""
    ### 🧠 What is Spaced Repetition?
    
    Spaced repetition is a learning technique that involves reviewing information at increasing intervals. 
    This method is based on the **forgetting curve** - the idea that we forget information over time unless we actively review it.
    
    ### 🎯 How to Choose the Right Pattern:
    
    - **🟢 Beginner Pattern (1, 3, 7, 16, 30 days)**
      - Perfect for complex new concepts
      - Gentle learning curve
      - Best for: New programming languages, complex theories
    
    - **🟡 Intermediate Pattern (1, 2, 4, 8, 15 days)**
      - Balanced approach for most topics
      - Good retention with reasonable effort
      - Best for: General skill building, regular coursework
    
    - **🔴 Aggressive Pattern (1, 2, 3, 5, 7 days)**
      - Intensive repetition for quick mastery
      - High effort, high retention
      - Best for: Exam preparation, urgent deadlines
    
    - **🔵 Long Rep Pattern (7, 16, 30 days)**
      - For concepts you already know well
      - Maintenance-level reviews
      - Best for: Previously learned material, periodic refreshers
    
    ### 💡 Tips for Success:
    
    1. **Be Specific**: "Review Python functions" instead of "Study Python"
    2. **Active Recall**: Test yourself, don't just re-read
    3. **Consistent Schedule**: Set a regular review time
    4. **Track Progress**: Use the analytics to see patterns
    5. **Adjust as Needed**: Switch patterns based on your mastery level
    
    ### 🔔 Reminder System:
    
    - Reminders are sent to your Google Calendar
    - Default time is 9:00 AM (customizable)
    - Each reminder includes the full task description
    - Reminders are automatically scheduled when you add a task
    """)

# Footer
st.markdown("---")
st.markdown(
    "<div style='text-align: center; color: #666;'>"
    "Made with ❤️ for effective learning | Spaced Repetition System v2.0"
    "</div>", 
    unsafe_allow_html=True
)
