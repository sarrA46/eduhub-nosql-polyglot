// Post-traitement MongoDB : typage + index
db = db.getSiblingDB("eduhub");

// Conversion des types
db.users.updateMany({}, [{ $set: { created_at: { $dateFromString: { dateString: "$created_at", format: "%Y-%m-%d %H:%M:%S" } } } }]);
db.ratings.updateMany({}, [{ $set: { created_at: { $dateFromString: { dateString: "$created_at", format: "%Y-%m-%d %H:%M:%S" } } } }]);
db.courses.updateMany({}, [{ $set: { tags: { $split: ["$tags", "|"] } } }]);

// Index
db.users.createIndex({ user_id: 1 }, { unique: true });
db.users.createIndex({ email: 1 }, { unique: true });
db.courses.createIndex({ course_id: 1 }, { unique: true });
db.courses.createIndex({ category: 1, level: 1 });
db.courses.createIndex({ title: "text", description: "text" });
db.ratings.createIndex({ rating_id: 1 }, { unique: true });
db.ratings.createIndex({ user_id: 1 });
db.ratings.createIndex({ course_id: 1 });

print("users=" + db.users.countDocuments() + " courses=" + db.courses.countDocuments() +
      " ratings=" + db.ratings.countDocuments());
