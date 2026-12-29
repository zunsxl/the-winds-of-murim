#pragma once

#include "MurimResidentTypes.h"

/**
 * Checks Residents.json after parsing. A fault in one row leaves out that person and nobody else, and names them.
 * A fault in the file as a whole leaves the compiled defaults.
 */
namespace MurimResidentValidator
{
	/** True when this row can stand in the city. OutFault names the field otherwise. */
	MURIMCORE_API bool IsValidResident(const FMurimResidentSpec& Resident, FString& OutFault);

	/**
	 * Removes unusable and repeated rows and sorts the rest by number. bValid stays true while anybody can stand.
	 * Warnings holds one entry for each row left out and each person without a row, and one for refused attention numbers.
	 */
	MURIMCORE_API FMurimConfigValidationResult ValidateResidents(FMurimResidentsConfig& InOutConfig);
}
