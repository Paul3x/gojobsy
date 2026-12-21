# After updating, you must run:
#   python manage.py populate_job_types

job_types_data = {
    "Helper/Job Assistant": {
        "description": "Roles focused on assisting professionals across various fields, providing additional support where needed.",
        "job_types": {
            "Cleaning": "Supporting cleaning professionals in residential or commercial settings.",
            "Construction": "Assisting in various construction tasks, providing support to contractors and tradespeople.",
            "Events": "Assisting with setup, coordination, and cleanup at events and gatherings.",
            "Lawncare": "Helping with garden maintenance activities."
        }
    },
    "Automotive": {
        "description": "Roles related to the repair, maintenance, and servicing of vehicles.",
        "job_types": {
            "Auto Detailing": "Cleaning and restoring the interior and exterior of vehicles.",
            "Auto Electrician": "Diagnosing and repairing electrical systems in vehicles.",
            "Auto Mechanic": "Diagnosing and repairing vehicle issues and performing routine maintenance.",
            "Body Shop Technician": "Repairing and restoring the body of vehicles after accidents.",
            "Diesel Mechanic": "Specializing in the maintenance and repair of diesel engines.",
            "Tire Technician": "Installing, balancing, and repairing tires on vehicles.",
            "Other": "Any other automotive-related tasks not listed."
        }
    },
    "Cleaning Services": {
        "description": "Jobs focused on maintaining cleanliness in various settings, including residential and commercial.",
        "job_types": {
            "Carpet Cleaner": "Specializing in cleaning carpets and upholstery.",
            "Commercial Cleaner": "Providing cleaning services specifically for businesses and offices.",
            "House Cleaner": "Providing cleaning services for residential homes.",
            "Janitor": "Maintaining cleanliness in commercial buildings and facilities.",
            "Other": "Any other cleaning services not listed."
        }
    },
    "Construction": {
        "description": "Skilled trades and labor roles involved in building, repairing, and maintaining structures.",
        "job_types": {
            "Carpenter": "Building, installing, and repairing structures made of wood or other materials.",
            "Concrete Finisher": "Pouring, leveling, and finishing concrete for various applications.",
            "Electrician": "Installing, maintaining, and repairing electrical systems and components.",
            "General Contractor": "Overseeing construction projects from start to finish, managing resources and timelines.",
            "Heavy Equipment Operator": "Operating machinery used in construction, such as bulldozers and excavators.",
            "Ironworker": "Installing structural and reinforcing iron and steel for buildings and other structures.",
            "Masonry": "Working with bricks, stones, and concrete to create structures and surfaces.",
            "Painter": "Applying paint, stain, and coatings to surfaces for aesthetic and protective purposes.",
            "Plumber": "Installing and repairing water and sewage systems in residential and commercial properties.",
            "Roofing": "Installing and repairing roofs to ensure proper weatherproofing.",
            "Drywall Installer": "Hanging, finishing, and repairing drywall for interior spaces.",
            "Siding": "Installing and repairing exterior siding to protect buildings from weather elements.",
            "Other": "Any other construction-related tasks not listed."
        }
    },
    "Food Services": {
        "description": "Roles related to food preparation, cooking, and serving in various establishments.",
        "job_types": {
            "Baker": "Specializing in making baked goods such as bread, pastries, and cakes.",
            "Bartender": "Preparing mixed beverages to customers.",
            "Chef": "Leading kitchen staff and creating menus for restaurants or events.",
            "Cook": "Preparing meals and managing kitchen operations.",
            "Dishwasher": "Cleaning dishes, utensils, and kitchen equipment in a restaurant or food service.",
            "Food Service Worker": "Assisting in various roles within food service establishments.",
            "Food Truck Operator": "Operating food trucks and serving food in various locations.",
            "Meal Preparation": "Prepping ingredients and meals for service or delivery.",
            "Server": "Taking orders and serving food and beverages to customers.",
            "Other": "Any other food service-related tasks not listed."
        }
    },
    "Handyman Services": {
        "description": "Providing a variety of repair and maintenance services for homes and businesses.",
        "job_types": {
            "Appliance Repair": "Diagnosing and fixing malfunctioning household appliances.",
            "Ceiling Fixture Installation": "Installing ceiling fixtures and fans safely and efficiently.",
            "Furniture Assembly": "Putting together packaged furniture",
            "General Repairs & Maintenance": "Performing various repairs and maintenance tasks in residential and commercial settings.",
            "Mechanical Repair": "Repairing and maintaining small engines and machinery, such as lawnmowers and outdoor equipment.",
        }
    },
    "Health and Personal Care": {
        "description": "Services focused on health, wellness, and personal care for individuals.",
        "job_types": {
            "Caregiver": "Offering personal care and companionship for individuals in need.",
            "Companion Care": "Providing companionship and support for elderly or disabled individuals.",
            "Health Coach": "Guiding individuals toward healthier lifestyle choices.",
            "Home Health Aide": "Providing in-home assistance for individuals with health needs.",
            "Nursing Assistant": "Supporting nurses in caring for patients in healthcare settings.",
            "Nutrition Consultant": "Providing advice on nutrition and healthy eating.",
            "Personal Trainer": "Designing and leading fitness programs for clients.",
            "Physical Therapy Aide": "Assisting physical therapists in providing therapy services.",
            "Other": "Any other health and personal care-related tasks not listed."
        }
    },
    "Home Improvement": {
        "description": "Services focused on enhancing and renovating residential spaces.",
        "job_types": {
            "Bathrooms": "Planning, execution, of bathroom renovating and remodeling.",
            "Cabinets": "Refinishing, refacing, and installing cabinets for kitchens and bathrooms.",
            "Carpet Installation": "Installing new carpet in homes or businesses to enhance aesthetics and comfort.",
            "Countertops": "Installing and upgrading countertops in kitchens and bathrooms.",
            "Furniture Refinishing": "Restoring and refurbishing furniture to extend its life and improve appearance.",
            "Hardwood and Laminate Flooring": "Installing and maintaining hardwood or laminate flooring for durability and style.",
            "Interior Design": "Planning and designing interior spaces for aesthetic appeal and functionality.",
            "Kitchens": "Planning, execution, of kitchen renovating and remodeling.",
            "Showers and Bath": "Replacing, renewing or installing baths and showers.",
            "Tiling": "Installing tiles for floors, walls, and backsplashes to enhance design.",
        }
    },
    "Home Services": {
        "description": "Services aimed at helping individuals manage their homes and personal tasks.",
        "job_types": {
            "Babysitter": "Caring for children in the absence of parents or guardians.",
            "Childproofing": "Making homes safer for children by installing safety devices and barriers.",
            "Furniture Assembly": "Assembling furniture pieces for homes or businesses.",
            "Grocery Shopping": "Shopping for groceries on behalf of clients.",
            "Holiday Decorating": "Setting up festive decorations for various holidays and occasions.",
            "Home Inspection": "Evaluating the condition of a home for buyers or sellers, assessing structural and safety issues.",
            "Home Organization": "Assisting with decluttering and organizing spaces in homes.",
            "Home Sitting": "Keeping an eye on homes while owners are away.",
            "Laundry": "Washing, drying, and folding laundry for clients.",
            "Other": "Any other home services not listed."
        }
    },
    "Landscaping": {
        "description": "Roles focused on maintaining outdoor spaces, including gardens, lawns, and parks.",
        "job_types": {
            "Arborist": "Specializing in the care and maintenance of trees.",
            "Commercial Landscaping": "Large-scale landscaping projects for businesses and public spaces.",
            "Irrigation Technician": "Installing and maintaining irrigation systems for efficient water use.",
            "Landscape Architect": "Planning and designing outdoor spaces professionally.",
            "Landscape Lighting": "Installing and maintaining outdoor lighting for aesthetic and security purposes.",
            "Mulch and Soil Delivery": "Delivering and spreading mulch or soil for gardens and landscaping projects.",
            "Residential Landscaping": "Design and implementation of landscaping for homes.",
            "Other": "Any other landscaping services not listed."
        }
    },
    "Maintenance and Repair": {
        "description": "Services focused on maintaining and repairing equipment, appliances, and buildings.",
        "job_types": {
            "Appliance Repair Technician": "Diagnosing and fixing household appliances like washers and refrigerators.",
            "Elevator Technician": "Installing and maintaining elevators and escalators.",
            "Hazardous Material Removal": "Safely removing hazardous materials, such as asbestos or lead paint, from properties.",
            "HVAC Repair Technician": "Maintaining and repairing heating and cooling systems.",
            "Locksmith": "Installing and repairing locks, safes, and security systems.",
            "Maintenance Worker": "Performing general maintenance and repairs in various settings.",
            "Pest Control": "Managing and eliminating pest infestations in residential and commercial properties.",
            "Water Heater Technician": "Installing and servicing water heating systems for homes and businesses.",
            "Other": "Any other maintenance and repair tasks not listed."
        }
    },
    "Outdoor Maintenance": {
        "description": "Services dedicated to maintaining the exterior of homes and outdoor spaces.",
        "job_types": {
            "Gutter Cleaning": "Clearing debris from gutters to ensure proper drainage.",
            "Lawn Mowing and Maintenance": "Cutting grass and maintaining lawns to ensure healthy growth.",
            "Pool Maintenance": "Regular upkeep of swimming pools, including cleaning and chemical balancing.",
            "Pressure Washing": "Cleaning surfaces such as driveways, patios, and siding using high-pressure water.",
            "Septic Tanks": "Maintaining and servicing septic tank systems to ensure proper function.",
            "Snow Removal": "Clearing snow from driveways, sidewalks, and patios during winter months.",
            "Well and Water": "Maintaining wells and ensuring safe water quality for homes.",
            "Window Washing": "Cleaning the exterior windows of residential properties.",
            "Other": "Any other outdoor maintenance services not listed."
        }
    },
    "Pet Services": {
        "description": "Services focused on the care and maintenance of pets.",
        "job_types": {
            "Pet Sitting": "Caring for pets in their home while the owners are away.",
            "Pet Walking": "Taking dogs for walks and providing exercise.",
            "Pet Grooming": "Cleaning and grooming pets for hygiene and aesthetics.",
            "Pet Boarding": "Providing care and shelter for pets while their owners are away.",
            "Pet Training": "Teaching pets obedience and behavioral skills.",
            "Dog Fencing": "",
            "Other": "Any other pet services not listed."
        }
    },
    "Miscellaneous Services": {
        "description": "A diverse range of services that don’t fit into the other categories.",
        "job_types": {
            "Errand Runner": "Running errands and completing tasks for clients.",
            "Packing and Moving": "Assisting with packing and moving belongings.",
            "Personal Shopper": "Assisting clients with shopping for clothing, gifts, and other items.",
            "Technology Setup": "Assisting clients with technology installations, such as TV or computer setups.",
            "Tutoring": "Providing academic support and instruction in various subjects.",
            "Other": "Any other services not listed."
        }
    },
    "Events": {
        "description": "Services related to event planning.",
        "job_types": {
            "Party Setup and Cleanup": "Helping to set up and clean up for events and parties.",
            "Wedding Planner": "Facilitating the design and execution of weddings.", 
            "DJ": "Providing on-site event entertainment.", 
            "Catering": "Providing quality food to scale for organized events.", 
            "Other": "Any other services not listed."
        }
    },
}
