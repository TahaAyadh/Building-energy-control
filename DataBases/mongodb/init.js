const target = db.getSiblingDB("smartenergy");

function checkResult(result) {
    if (!result.ok) throw new Error(result.errmsg || "MongoDB command failed");
}

const schemas = {
    buildings: {
        required: ["_id", "address"],
        properties: {
            _id: { bsonType: "string" },
            address: { bsonType: "string", minLength: 1 }
        }
    },

    floors: {
        required: ["_id", "floor_number"],
        properties: {
            _id: { bsonType: "string" },
            floor_number: { bsonType: "int" }
        }
    },

    rooms: {
        required: ["_id", "name"],
        properties: {
            _id: { bsonType: "string" },
            name: { bsonType: "string", minLength: 1 }
        }
    },

    devices: {
        required: [
            "_id",
            "name",
            "status",
            "rated_power_w",
            "grade",
            "policy_status"
        ],
        properties: {
            _id: { bsonType: "string" },
            name: { bsonType: "string" },
            status: { bsonType: "bool" },
            rated_power_w: {
                bsonType: ["double", "int", "long"],
                minimum: 0
            },
            grade: {
                enum: ["A", "B", "C", "D", "E"]
            },
            policy_status: { bsonType: "bool" }
        }
    },

    control_policies: {
        required: [
            "_id",
            "grade",
            "approval_r",
            "allowed_actions",
            "auto_shutdown",
            "deviation_threshold"
        ],
        properties: {
            _id: { bsonType: "string" },
            grade: {
                enum: ["A", "B", "C", "D", "E"]
            },
            approval_r: { bsonType: "bool" },
            allowed_actions: {
                bsonType: "array",
                minItems: 1,
                uniqueItems: true,
                items: {
                    enum: [
                        "ALERT",
                        "REQUEST_APPROVAL",
                        "CONTROLLED_SHUTDOWN",
                        "POWER_OFF"
                    ]
                }
            },
            auto_shutdown: { bsonType: "bool" },
            deviation_threshold: {
                bsonType: ["double", "int", "long"],
                minimum: 0
            }
        }
    },

    sensors: {
        required: ["_id", "ip_address", "status"],
        properties: {
            _id: { bsonType: "string" },
            ip_address: {
                bsonType: ["string", "null"]
            },
            status: { bsonType: "bool" },
            mac_address: { bsonType: "string" },
            mqtt_prefix: { bsonType: "string" }
        }
    }
};

for (const [name, schema] of Object.entries(schemas)) {
    const options = {
        validator: {
            $jsonSchema: {
                bsonType: "object",
                ...schema
            }
        },
        validationLevel: "moderate",
        validationAction: "error"
    };

    if (!target.getCollectionNames().includes(name)) {
        target.createCollection(name, options);
        print("Created: " + name);
    } else {
        checkResult(target.runCommand({
            collMod: name,
            ...options
        }));
        print("Updated: " + name);
    }
}

for (const name of ["anomalies", "actions"]) {
    if (!target.getCollectionNames().includes(name)) {
        target.createCollection(name);
        print("Created: " + name);
    }
}

target.devices.createIndex(
    { grade: 1 },
    { name: "grade_1" }
);

target.control_policies.createIndex(
    { grade: 1 },
    { unique: true, name: "grade_unique" }
);

target.sensors.createIndex(
    { mqtt_prefix: 1 },
    {
        unique: true,
        name: "mqtt_prefix_unique_string",
        partialFilterExpression: { mqtt_prefix: { $type: "string" } }
    }
);

// Keep uniqueness enforced throughout the migration.
const legacy = target.sensors.getIndexes().find(i => i.name === "mqtt_prefix_1");
if (legacy && legacy.unique && !legacy.partialFilterExpression &&
    Object.keys(legacy.key).length === 1 && legacy.key.mqtt_prefix === 1) {
    checkResult(target.sensors.dropIndex(legacy.name));
}

print("MongoDB initialization completed successfully.");