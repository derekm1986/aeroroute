from parsers.cdr_parser import cdr_dict_maker

def cdr_finder_dep_arr(dep_airport, arr_airport):
    cdr_dict = cdr_dict_maker()
    result_list = []
    for key, val in cdr_dict.items():
        if dep_airport in val.dep_airport and arr_airport in val.arr_airport:
            result_list.append(val)
    # distance is an error message if the route could not be computed, list those last
    result_list = sorted(result_list, key=lambda x: (isinstance(x.distance, str), x.distance))

    return result_list
