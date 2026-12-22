// Campus Meal Pass — MongoDB Initialization Script
db = db.getSiblingDB("campus_meal_pass");

db.createCollection("kitchen_profiles");
db.kitchen_profiles.createIndex({ kitchen_id: 1 }, { unique: true });

db.createCollection("weekly_menus");
db.weekly_menus.createIndex({ kitchen_id: 1 }, { unique: true });

db.createCollection("reviews");
db.reviews.createIndex({ kitchen_id: 1, created_at: -1 });
db.reviews.createIndex({ user_id: 1, created_at: -1 });
