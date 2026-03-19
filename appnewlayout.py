import streamlit as st

# ---- 1. Simple authentication simulation ----
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

def login():
    st.session_state.logged_in = True

def logout():
    st.session_state.logged_in = False

if not st.session_state.logged_in:
    st.title("EcoSentinel")
    st.header("Sign In / Sign Up")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Sign In"):
            login()
    with col2:
        if st.button("Create Account"):
            login()
    st.stop()  # Stop showing the rest until logged in

# ---- 2. Sidebar: Hamburger-type menu ----
st.sidebar.title("Menu")
page = st.sidebar.radio(
    "",
    options=["Camera", "Calculator", "Game", "EcoPet"],
)

st.sidebar.markdown("---")
st.sidebar.button("Sign Out", on_click=logout)

# EcoPet graphic in sidebar
st.sidebar.subheader("EcoPet")
st.sidebar.image(
    "https://cdn.pixabay.com/photo/2016/03/31/19/56/avatar-1295429_1280.png",
    width=80,
    caption="Your Pet (placeholder)",
)

# ---- 3. Main Display Area ----

if page == "Camera":
    st.header("Camera")
    st.write("Take photo or upload card")
    st.camera_input("Capture Image")
    st.file_uploader("Upload image", type=["jpg", "jpeg", "png"])
elif page == "Calculator":
    st.header("Carbon Footprint Calculator")
    st.write("Estimate your environmental impact below.")
    st.number_input("Monthly electricity use (kWh)", min_value=0.0, value=200.0, step=10.0)
    st.number_input("Miles driven per week", min_value=0.0, value=100.0, step=1.0)
    st.number_input("Trash bags per week", min_value=0.0, value=2.0, step=1.0)
    # (Add more calculator logic & output/results here as you copy from main code)
elif page == "Game":
    st.header("Game Mode (Coming Soon)")
    st.write("Have fun while learning about recycling!")
elif page == "EcoPet":
    st.header("EcoPet - Your Eco Companion")
    st.image(
        "https://cdn.pixabay.com/photo/2016/03/31/19/56/avatar-1295429_1280.png",
        use_column_width=True
    )
    st.write("Your EcoPet appears here. (Customize with your graphics and logic!)")

# (You can enhance/add styles, coloring, logic for hamburger icon, pet XP, etc)